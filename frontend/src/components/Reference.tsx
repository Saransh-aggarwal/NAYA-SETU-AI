import type { Source } from "../types";

export function Reference({ item }: { item: Source }) {
  return (
    <aside>
      <small>OFFICIAL REFERENCE</small>
      <p>{item.text}</p>
      <a href={item.url} target="_blank" rel="noreferrer">
        {item.title} ↗
      </a>
    </aside>
  );
}
