// The "Sign in with ChatGPT" card, right after the OpenAI API card in Setup's Providers block (3.6.0.51;
// studio/setup_chatgpt_api.py, docs/MODELS-openai-codex.md "Sign in with ChatGPT"): OpenAI's models on the person's
// ChatGPT plan, no API key. One line says what Sign in does before anything opens. Sign in opens OpenAI's page through
// Halo's opener on the machine Studio runs on and shows "waiting" with a Cancel (and the page's address, for a
// Studio on another machine); then "signed in" and Sign out. The card reads its state once when it mounts and polls
// only while a sign-in waits; nothing opens on load. Never a token on the page.
import { useEffect, useState } from "react";
import { api, ApiError } from "../../lib/api";
import { Button } from "../../lib/ui";

type Signin = { state: string; line: string; url: string };
export type ChatGPTState = { signed_in: boolean; status: string[]; models: string[]; before: string; signin: Signin };
type Said = { ok: boolean; lines: string[] };

function Row({ text, testid }: { text: string; testid: string }) {
  return <div className="su-cp-row mono" title={text} data-testid={testid}>{text}</div>;
}

export function ChatGPTCard() {
  const [s, setS] = useState<ChatGPTState | null>(null);
  const [said, setSaid] = useState<Said | null>(null);
  const [busy, setBusy] = useState(false);
  const load = () => api.get<ChatGPTState>("setup/chatgpt").then(setS, () => undefined);
  useEffect(() => void load(), []);
  const waiting = s?.signin.state === "waiting";
  useEffect(() => {
    if (!waiting) return;
    const t = window.setInterval(() => void load(), 1000);
    return () => window.clearInterval(t);
  }, [waiting]);
  const post = async (path: string) => {
    setBusy(true);
    try {
      const { lines, ...rest } = await api.post<ChatGPTState & { lines?: string[] }>(path, {});
      setS(rest as ChatGPTState);
      setSaid(lines?.length ? { ok: true, lines } : null);
    } catch (e) {
      setSaid({ ok: false, lines: e instanceof ApiError && e.problems.length ? e.problems : [e instanceof Error ? e.message : String(e)] });
    } finally {
      setBusy(false);
    }
  };
  if (!s) return null;
  const sign = s.signin;
  return (
    <section className="su-card su-cp" data-testid="setup-chatgpt" data-set={s.signed_in || undefined} data-signed-in={s.signed_in || undefined}>
      <div className="su-card-head">
        <span className="su-card-title">OpenAI (ChatGPT plan)</span>
        <span className="su-mark mono" data-on={s.signed_in || undefined} data-testid="setup-chatgpt-mark">
          {s.signed_in ? "signed in" : waiting ? "waiting" : "-"}
        </span>
      </div>
      {s.status.map((line, i) => <Row key={i} text={line} testid="setup-chatgpt-status" />)}
      {!s.signed_in && !waiting && <Row text={s.before} testid="setup-chatgpt-before" />}
      <div className="su-card-row">
        {!waiting && (
          <Button size="sm" variant="primary" disabled={busy} onClick={() => void post("setup/chatgpt/signin")}
                  title={s.before} data-testid="setup-chatgpt-signin">
            {s.signed_in ? "Sign in again" : "Sign in with ChatGPT"}
          </Button>
        )}
        {waiting && (
          <Button size="sm" variant="ghost" disabled={busy} onClick={() => void post("setup/chatgpt/cancel")}
                  title="ends the waiting sign-in" data-testid="setup-chatgpt-cancel">
            Cancel
          </Button>
        )}
        <Button size="sm" variant="ghost" disabled={busy || !s.signed_in} onClick={() => void post("setup/chatgpt/signout")}
                title="revokes the sign-in at OpenAI and removes the refresh token from the env file" data-testid="setup-chatgpt-signout">
          Sign out
        </Button>
      </div>
      {sign.line && <Row text={sign.line} testid="setup-chatgpt-signin-line" />}
      {waiting && sign.url && (
        <a className="su-cp-row mono" href={sign.url} target="_blank" rel="noreferrer noopener" data-testid="setup-chatgpt-url"
           title="no tab opened? open OpenAI's sign-in page from here (it answers to this machine)">
          Open OpenAI's sign-in page
        </a>
      )}
      {said && <pre className="su-lines mono" data-ok={said.ok || undefined} data-testid="setup-chatgpt-lines">{said.lines.join("\n")}</pre>}
    </section>
  );
}
