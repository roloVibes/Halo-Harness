// 3.6.0.44: where a line that is placed by its own time goes in the Feed's list (liveFeed.ts addLine: a backlog
// entry, and a line the agent tree says at the row's own time, liveTree.ts).
import type { LiveLine } from "./liveTypes";

/** The index `line` goes in at: after every line of an earlier or the same time. Two lines can carry one and the same
 *  time: Windows' clock under Python 3.12 ticks coarsely (two readings taken back to back are one number), so an
 *  agent's start and its first line, or a helper's end and its run's end, can be one time. Among the lines of the
 *  line's own time a run's end lines (`runEnd`: its end words, the assessment line under them) stay last: nothing
 *  placed by time lands under them but another of them. And an agent's start the tree says (an `own` spawn) stands
 *  before that agent's own lines. Before, a start of one time with its agent's first line landed under that line. */
export function placeByTime(lines: LiveLine[], line: LiveLine): number {
  let i = lines.length;
  while (i > 0 && lines[i - 1].ts > line.ts) i--;
  if (!line.runEnd) for (let j = i; j > 0 && lines[j - 1].ts === line.ts; j--) if (lines[j - 1].runEnd) i = j - 1;
  if (line.own && line.kind === "spawn") for (let j = i; j > 0 && lines[j - 1].ts === line.ts; j--) if (lines[j - 1].key === line.key) i = j - 1;
  return i;
}
