// The Feed's head (3.1.5.0 R3; 3.6.0.36, the owner: "session tab has many buttons that take space and we do not
// need ... that entire section about the live feed takes up space and should be removed or shrunk"): ONE row, from the
// first draw: how many agents work and how many lines it holds, the "only <agent>" chip while one is pinned and the pair
// chip while narrowed to one pair's talk (each takes its narrowing off), the mode word (ModeWord.tsx) and the offline
// chip (OfflineChip.tsx), the session it shows in words (FeedSession.tsx: cut with "...", the whole in its hover; "N
// other sessions running" opens the list only while another runs), then at the row's end Follow, Full output (every row whole, feedView.ts), Timeline (the strip
// under the head, off until turned on: feedView.ts), Screenshot and Export (TraceExport.tsx). Follow is on from the load; scrolling up pauses it, the newest row again takes it back (follow.ts).
// Steering opens from a row ("steer ▸", `s` on a row) or Screenshot; the Steer box keeps Pause and Stop. 3.3.6.0 R6:
// Screenshot captures the display of the machine the session's harness runs on and attaches it to the next steer
// (steerImage.ts): from a Mac or Kali driving this Studio, it is this PC's screen.
import { Button, Icon } from "../../lib/ui";
import { short } from "../orchestra/format";
import { fleet, findAgent, useFleet } from "../fleet/store";
import { OfflineChip } from "./OfflineChip";
import { ModeWord } from "./ModeWord";
import { openSteer, pinTo } from "./steer";
import { takeScreenshot, useSteerImage } from "./steerImage";
import { chosenSession, sess, useSession } from "./store";
import { TraceExport } from "./TraceExport";
import { FeedPlan } from "./FeedPlan";
import { FeedSession } from "./FeedSession";
import { toggleFullOutput, toggleTimeline, useFullOutput, useTimelineShown } from "./feedView";
import { guestLine, isGuest } from "./promptWords";

/** 3.3.16.2: Live narrowed to one pair's talk (Conversations' "show in Live"); the chip shows everything again. */
function PairChip() {
  const pair = useSession((s) => s.pair);
  if (!pair) return null;
  const name = (k: string) => (k.startsWith("machine:") ? k.slice(8) : findAgent(fleet.get(), k)?.a.name || k.split("|")[2] || "?");
  const [a, b] = pair.split(">");
  return (
    <button type="button" className="slv-pinned mono" data-testid="live-pair-chip" onClick={() => sess.update(() => ({ pair: "" }))} title="Show every row again">
      only {short(name(a), 14)} ↔ {short(name(b), 14)} <Icon name="close" size={12} />
    </button>
  );
}

function ShotButton() {
  const ss = useFleet(chosenSession);
  const hid = useFleet((s) => s.scope.harness || "local");
  const busy = useSteerImage((s) => s.busy);
  return (
    <Button size="sm" variant="ghost" icon={<Icon name="eye" />} disabled={!ss || busy || isGuest(ss)} data-testid="session-live-screenshot"
            onClick={() => {
              if (!ss) return;
              openSteer(); // 3.6.0.11: the capture is the open box's chip
              void takeScreenshot(hid, ss.session_id, ss.model);
            }}
            title={!ss ? "No session to attach a screenshot to" : isGuest(ss) ? guestLine(ss) : "Capture the screen of the machine this session's harness runs on (a Mac " +
              "or Kali driving this Studio captures this PC's screen) and attach it to your next steer"}>
      {busy ? "Capturing..." : "Screenshot"}
    </Button>
  );
}

/** 3.6.0.36 (point 8): the timeline strip under the head, off until turned on here (kept for this browser: feedView.ts). */
function TimelineToggle() {
  const on = useTimelineShown();
  return (
    <Button size="sm" variant={on ? "primary" : "ghost"} icon={<Icon name="pulse" />} aria-pressed={on} data-testid="session-live-timeline-toggle"
            onClick={toggleTimeline} title="Show the timeline">
      Timeline
    </Button>
  );
}

/** 3.6.0.36 (point 7): every row of the Feed whole, the rows that arrive later too (kept for this browser: feedView.ts). */
function FullToggle() {
  const on = useFullOutput();
  return (
    <Button size="sm" variant={on ? "primary" : "ghost"} icon={<Icon name="file" />} aria-pressed={on} data-testid="session-live-full-output"
            onClick={toggleFullOutput} title="Show every row in full, and keep doing so for new rows">
      Full output
    </Button>
  );
}

function OfflineSlot() {
  const ss = useFleet(chosenSession);
  const local = useFleet((s) => (s.scope.harness || "local") === "local");
  return local ? <OfflineChip sid={ss?.session_id} /> : null;
}

export function LiveHead({ working, count, onFollow, following }: { working: number; count: number; onFollow: () => void; following: boolean }) {
  const pin = useSession((s) => s.pin);
  const pinned = pin ? findAgent(fleet.get(), pin) : null;
  return (
    <header className="slv-head" data-testid="session-live-head">
      <span className="mono muted slv-counts" data-testid="session-live-counts">
        {working} working · {count} line{count === 1 ? "" : "s"}
      </span>
      {pinned && (
        <button type="button" className="slv-pinned mono" data-testid="session-live-pinned" onClick={() => pinTo("")} title="Show every agent again (Esc)">
          only {short(pinned.a.name || pinned.a.agent_id, 20)} <Icon name="close" size={12} />
        </button>
      )}
      <PairChip />
      <ModeWord />
      <OfflineSlot />
      <FeedSession />
      <div className="fac-filters slv-picks">
        <Button size="sm" variant={following ? "primary" : "ghost"} icon={<Icon name="follow" />} aria-pressed={following} data-testid="session-live-follow"
                onClick={onFollow} title="Keep the newest line in view; scrolling up pauses it, scrolling back to the newest line takes it again">
          Follow
        </Button>
        <FullToggle />
        <TimelineToggle />
        <ShotButton />
        <TraceExport where="head" />
      </div>
      <FeedPlan />
    </header>
  );
}
