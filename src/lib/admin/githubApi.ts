/**
 * Thin wrapper around the GitHub REST Contents API. Every "save" in the
 * admin dashboard is a real git commit to this repo, made with the
 * logged-in user's own OAuth token - there's no separate database.
 * GitHub itself is the CMS backend: it already has auth, versioning,
 * and (via the existing Actions workflow) a deploy pipeline.
 */

const OWNER = "hassanireza";
const REPO = "hassanireza.github.io";
const BRANCH = "main";
const API_ROOT = `https://api.github.com/repos/${OWNER}/${REPO}`;

/** Fired when GitHub rejects the sign-in token, so the dashboard can ask to sign in again. */
export const AUTH_EXPIRED_EVENT = "gh-admin-auth-expired";

export const SESSION_EXPIRED_MESSAGE = "Your GitHub session has expired. Sign in again to keep editing.";

export class GitHubApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

export const NETWORK_MESSAGE =
  "Couldn't reach GitHub (the connection dropped or timed out). Nothing was lost - tap again to retry.";

const sleep = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));

/** Builds the error for a failed response; a 401 also tells the dashboard to sign out. */
async function failure(res: Response, fallback: string): Promise<GitHubApiError> {
  if (res.status === 401) {
    window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT));
    return new GitHubApiError(SESSION_EXPIRED_MESSAGE, 401);
  }
  const body = await res.json().catch(() => ({}));
  return new GitHubApiError(body.message || fallback, res.status);
}

function authHeaders(token: string): Record<string, string> {
  return {
    Authorization: `Bearer ${token}`,
    Accept: "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
  };
}

/** Responses worth trying again: GitHub hiccups and rate-limit pauses. */
function retryDelay(res: Response, attempt: number): number | null {
  if ([500, 502, 503, 504].includes(res.status)) return 700 * 2 ** attempt;
  if (res.status === 429 || res.status === 403) {
    const after = Number(res.headers.get("retry-after"));
    if (after > 0 && after <= 20) return after * 1000;
    if (res.status === 429) return 1500 * 2 ** attempt;
  }
  return null;
}

interface RequestOptions extends Omit<RequestInit, "headers"> {
  headers?: Record<string, string>;
  timeoutMs?: number;
  retries?: number;
}

/**
 * Every GitHub call goes through here. This is the fix for the intermittent
 * "Couldn't publish. Check your connection and try again." error:
 *
 *  1. cache: "no-store" - GitHub answers GETs with `Cache-Control: private,
 *     max-age=60`, so the browser happily served a file's *old* sha for up to
 *     a minute after a save. The next write then carried a stale sha and was
 *     rejected (409), and the "retry with a fresh sha" lookup was served from
 *     the same stale cache, so it failed again.
 *  2. A timeout - on mobile/LTE a stalled socket (Safari: "Load failed")
 *     would otherwise hang or throw a bare TypeError.
 *  3. Retries with backoff for dropped connections, 5xx and rate limits. A
 *     publish is ~8 sequential requests; one flaky hop used to fail it all.
 */
async function request(token: string, url: string, init: RequestOptions = {}): Promise<Response> {
  const { timeoutMs = init.method && init.method !== "GET" ? 60000 : 20000, retries = 3, headers, ...rest } = init;
  for (let attempt = 0; ; attempt++) {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), timeoutMs);
    try {
      const res = await fetch(url, {
        ...rest,
        headers: { ...authHeaders(token), ...headers },
        cache: "no-store",
        signal: ctrl.signal,
      });
      clearTimeout(timer);
      const wait = attempt < retries ? retryDelay(res, attempt) : null;
      if (wait !== null) {
        await sleep(wait);
        continue;
      }
      return res;
    } catch {
      clearTimeout(timer);
      if (attempt >= retries) throw new GitHubApiError(NETWORK_MESSAGE, 0);
      await sleep(600 * 2 ** attempt);
    }
  }
}

const toBase64 = (text: string) => {
  const bytes = new TextEncoder().encode(text);
  let bin = "";
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(bin);
};

const fromBase64 = (b64: string) => {
  const bin = atob(b64.replace(/\s/g, ""));
  return new TextDecoder().decode(Uint8Array.from(bin, (c) => c.charCodeAt(0)));
};

/** Confirms the token actually belongs to the repo owner, not just any GitHub user. */
export async function getAuthenticatedUser(token: string): Promise<{ login: string; avatar_url: string }> {
  const res = await request(token, "https://api.github.com/user");
  if (!res.ok) throw await failure(res, "Could not verify your GitHub identity.");
  return res.json();
}

/** Cheap check that the token still works, run before a long upload so it cannot fail halfway. */
export async function assertSignedIn(token: string): Promise<void> {
  await getAuthenticatedUser(token);
}

export interface RepoEntry {
  name: string;
  path: string;
  sha: string;
  type: string;
}

/** Lists a folder in the repo. A folder that does not exist yet is an empty list. */
export async function listDir(token: string, path: string): Promise<RepoEntry[]> {
  const res = await request(token, `${API_ROOT}/contents/${path}?ref=${BRANCH}`);
  if (res.status === 404) return [];
  if (!res.ok) throw await failure(res, `Could not read the ${path} folder.`);
  const data = await res.json();
  return Array.isArray(data) ? data : [];
}

interface GetFileResult {
  content: string; // decoded text
  sha: string; // required to overwrite the file
}

export async function getFile(token: string, path: string): Promise<GetFileResult | null> {
  const url = `${API_ROOT}/contents/${path}?ref=${BRANCH}`;
  const res = await request(token, url);
  if (res.status === 404) return null;
  if (!res.ok) throw await failure(res, `Could not read ${path}.`);
  const data = await res.json();
  let content: string;
  if (data.content) {
    content = fromBase64(data.content);
  } else {
    // Files over 1 MB come back with empty content; fetch the raw body instead.
    const raw = await request(token, url, { headers: { Accept: "application/vnd.github.raw+json" } });
    if (!raw.ok) throw await failure(raw, `Could not read ${path}.`);
    content = await raw.text();
  }
  return { content, sha: data.sha };
}

/**
 * Looks up just the sha of a file without trying to decode its content as
 * UTF-8 text - safe to call on binary files (images). Returns null if the
 * file doesn't exist yet.
 */
export async function getFileSha(token: string, path: string): Promise<string | null> {
  const res = await request(token, `${API_ROOT}/contents/${path}?ref=${BRANCH}`);
  if (res.status === 404) return null;
  if (!res.ok) throw await failure(res, `Could not check ${path}.`);
  const data = await res.json();
  return data.sha ?? null;
}

/** One PUT. Throws GitHubApiError (status 409/422 = stale or missing sha) on rejection. */
async function putOnce(token: string, path: string, base64: string, message: string, sha?: string): Promise<void> {
  const res = await request(token, `${API_ROOT}/contents/${path}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, content: base64, branch: BRANCH, ...(sha ? { sha } : {}) }),
  });
  if (!res.ok) throw await failure(res, `Could not save ${path}.`);
}

const isShaConflict = (e: unknown) => e instanceof GitHubApiError && (e.status === 409 || e.status === 422);

/**
 * Writes a file whose full content we already own (an image, a source file).
 * If GitHub reports a stale/missing sha - including the case where an earlier
 * attempt landed but its response was lost on the network - the live sha is
 * re-read (uncached) and the write is retried. If the live file already holds
 * exactly our content, the earlier attempt worked and we are done.
 */
async function putFile(token: string, path: string, base64: string, message: string, sha?: string): Promise<void> {
  let currentSha = sha;
  for (let attempt = 0; ; attempt++) {
    try {
      return await putOnce(token, path, base64, message, currentSha);
    } catch (e) {
      if (!isShaConflict(e) || attempt >= 3) throw e;
      const res = await request(token, `${API_ROOT}/contents/${path}?ref=${BRANCH}`);
      if (res.status === 404) {
        currentSha = undefined;
      } else if (res.ok) {
        const live = await res.json();
        if (live.content && live.content.replace(/\s/g, "") === base64) return;
        currentSha = live.sha;
      } else {
        throw await failure(res, `Could not check ${path}.`);
      }
      await sleep(400 * (attempt + 1));
    }
  }
}

/** Writes (creates or updates) a text file, committing directly to BRANCH. */
export async function putTextFile(
  token: string,
  path: string,
  content: string,
  message: string,
  sha?: string,
): Promise<void> {
  await putFile(token, path, toBase64(content), message, sha);
}

/**
 * Writes a binary file (an uploaded/converted image) from a base64 payload
 * (no data: prefix). Pass `sha` when overwriting an existing file.
 */
export async function putBinaryFile(
  token: string,
  path: string,
  base64Content: string,
  message: string,
  sha?: string,
): Promise<void> {
  await putFile(token, path, base64Content, message, sha);
}

/**
 * Safe read-modify-write for shared JSON files. `transform` receives the LIVE
 * file text (null if it does not exist yet) and returns the new text, or null
 * for "nothing to change". On a conflict it re-reads and re-applies the change
 * on top of whatever is now there, so a concurrent or stale-cache write can
 * never be lost or overwrite someone else's change. If a previous attempt
 * actually landed (response lost), the re-read sees our content and stops.
 */
export async function updateTextFile(
  token: string,
  path: string,
  transform: (current: string | null) => string | null,
  message: string,
): Promise<void> {
  let lastWritten: string | null = null;
  for (let attempt = 0; ; attempt++) {
    const latest = await getFile(token, path);
    if (lastWritten !== null && latest && latest.content === lastWritten) return;
    const next = transform(latest ? latest.content : null);
    if (next === null) return;
    lastWritten = next;
    try {
      return await putOnce(token, path, toBase64(next), message, latest?.sha);
    } catch (e) {
      if (!isShaConflict(e) || attempt >= 3) throw e;
      await sleep(400 * (attempt + 1));
    }
  }
}

/**
 * Deletes a file from BRANCH (a real commit). Resolves to false when the
 * file is already gone (404), so callers can treat "already deleted" as
 * success. GitHub requires the blob sha of the file being removed.
 */
export async function deleteFile(token: string, path: string, message: string, knownSha?: string): Promise<boolean> {
  let sha = knownSha ?? (await getFileSha(token, path));
  for (let attempt = 0; ; attempt++) {
    if (!sha) return false;
    const res = await request(token, `${API_ROOT}/contents/${path}`, {
      method: "DELETE",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, sha, branch: BRANCH }),
    });
    if (res.status === 404) return false;
    if (res.ok) return true;
    if ((res.status === 409 || res.status === 422) && attempt < 2) {
      sha = await getFileSha(token, path);
      continue;
    }
    throw await failure(res, `Could not delete ${path}.`);
  }
}
