// The Feed's session words (3.6.0.11, reader E (d); the owner: "The session gui view doesn't synch with the terminal"):
// the head names the session the Feed, its Steer box and the Prompt box speak of, in the Prompt header's words (<folder>
// · <title> · started HH:MM · in a terminal). 3.6.0.36 (the owner: "change session button - what does that do? idk if
// we even need that"): on the head's one row, cut with "..." where the row has no room (the whole line in its hover,
// never a second row); "{n} other session(s) running" shows only while another session is open and opens the list
// (the Prompt drawer's head keeps Change session). When Session moved by itself to a newer session (store.ts, pick.ts
// autoPick) the words say so for LINE_MS: "Now typing into <folder> · <title>.".
import { useEffect, useState } from "react";
import { ChangeSession, useWatched, Words } from "./ChangeSession";
import { autoMovedTo } from "./pick";
import { headLine, LINE_MS, movedLine, othersLine } from "./promptWords";

export function FeedSession() {
  const { pick, row, rows } = useWatched();
  const [moved, setMoved] = useState("");
  useEffect(() => {
    if (!autoMovedTo(pick)) return void setMoved("");
    setMoved(pick);
    const t = window.setTimeout(() => setMoved(""), LINE_MS);
    return () => window.clearTimeout(t);
  }, [pick]);
  const others = rows.filter((r) => r.session_id !== row?.session_id).length;
  const said = row && moved === row.session_id ? movedLine(row, false) : "";
  return (
    <span className="slv-session" data-testid="session-feed-session" data-sid={row?.session_id || undefined}>
      <span className="slv-session-words" data-testid="session-feed-words" data-line={said ? "moved" : undefined}
            title={said || (row ? `${headLine(row, Date.now())}${row.cwd ? "\n" + row.cwd : ""}` : undefined)}>
        {said ? <span className="spp-moved">{said}</span> : row ? <Words row={row} now={Date.now()} /> : <span className="muted">no session</span>}
      </span>
      <ChangeSession rows={rows} pick={pick} testid="session-feed-others" chip={othersLine(others)} />
    </span>
  );
}
