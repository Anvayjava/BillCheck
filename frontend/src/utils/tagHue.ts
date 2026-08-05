// Number of distinct tag color themes defined in App.css as
// .tag-hue-0 .. .tag-hue-N. Purely a visual grouping — deterministic per
// topic string so the same policy area always renders the same color.
const HUE_COUNT = 6;

export function hueForTopic(topic: string): number {
  let hash = 0;
  for (let i = 0; i < topic.length; i += 1) {
    hash = (hash * 31 + topic.charCodeAt(i)) % HUE_COUNT;
  }
  return hash;
}
