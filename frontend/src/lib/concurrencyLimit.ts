// A page of bill cards can mount dozens at once, each wanting to fetch its
// own summary. Without a cap, that fires everything simultaneously and can
// overwhelm the backend (confirmed: 30 concurrent summary requests hung the
// dev server entirely). This queues work so only a few requests are ever
// in flight at once, app-wide — a plain module-level singleton, since the
// limit must apply across every mounted component, not per-component.
const MAX_CONCURRENT = 4;
let active = 0;
const queue: Array<() => void> = [];

function runNext(): void {
  if (active >= MAX_CONCURRENT) return;
  const task = queue.shift();
  if (!task) return;
  active += 1;
  task();
}

export function runLimited<T>(fn: () => Promise<T>): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    queue.push(() => {
      fn()
        .then(resolve, reject)
        .finally(() => {
          active -= 1;
          runNext();
        });
    });
    runNext();
  });
}
