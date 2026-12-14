import map from '../../../frontend/src/lib/ch-map.json';
import list from '../../public/overview/de/communes.json';

// The site's map (frontend/src/lib/Map.svelte): five steps by quantiles of the communes' document
// counts, hatched where robots.txt refuses the crawler.
export type Shape = {id: number; d: string; cx: number; cy: number; level: number; restricted: boolean};

const counts = list
  .map((c) => c.documents)
  .filter((n) => n > 0)
  .sort((a, b) => a - b);
const breaks = [...new Set([1, 2, 3, 4].map((i) => counts[Math.floor((counts.length * i) / 5)]))].filter(
  (b) => b > counts[0],
);
const level = (n: number) => (n > 0 ? 1 + breaks.filter((b) => n >= b).length : 0);

// the middle of a shape's corners, for the order in which the communes appear
const middle = (d: string) => {
  const n = d.match(/-?[\d.]+/g)!.map(Number);
  const mean = (odd: number) => n.filter((_, i) => i % 2 === odd).reduce((a, b) => a + b, 0) / (n.length / 2);
  return {cx: mean(0), cy: mean(1)};
};

const shapes: Record<string, string> = map.municipalities;
export const communes: Shape[] = list
  .filter((c) => shapes[c.bfs_id])
  .map((c) => ({
    id: c.bfs_id,
    d: shapes[c.bfs_id],
    ...middle(shapes[c.bfs_id]),
    level: level(c.documents),
    restricted: c.register_status === 'blocked_robots',
  }));
export const cantons = map.cantons.map((c) => c.d);
export const lakes: string[] = map.lakes;
export const {width, height} = map.projection;
export const withDocuments = counts.length;
