// 3.6.0.32 M ("the model you pick is the model you get"): a pointer RESTING on a row of the picker. A field that wants
// to say what a pick would change before it is made (Session's Cost drawer: what switching main to that model changes)
// passes `onRest`: it is called once the highlighted row has stayed the same and the pointer has not moved for REST_MS,
// never while the pointer moves. `rested` is the row rested on while it is still the highlighted one. `left`: the pointer
// left the list (it never rested on the row it crossed): the wait is dropped.
import { useEffect, useRef, useState } from "react";

export const REST_MS = 400;

export function useRest(hot: string | undefined, onRest?: (ref: string) => void): { rested: string | undefined; moved: () => void; left: () => void } {
  const [rested, setRested] = useState<string | undefined>(undefined);
  const timer = useRef<number | undefined>(undefined);
  const now = useRef(hot);
  now.current = hot;
  const moved = () => {
    if (!onRest) return;
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => {
      const ref = now.current;
      if (ref) {
        setRested(ref);
        onRest(ref);
      }
    }, REST_MS);
  };
  const left = () => window.clearTimeout(timer.current);
  useEffect(moved, [hot]); // eslint-disable-line react-hooks/exhaustive-deps -- a new highlighted row starts the wait anew
  useEffect(() => () => window.clearTimeout(timer.current), []);
  return { rested: rested !== undefined && rested === hot ? rested : undefined, moved, left };
}
