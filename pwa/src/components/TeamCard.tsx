import { ArrowUpRight, Trash2 } from "lucide-react";
import type { CSSProperties } from "react";

const accents = ["#c8f169", "#f0a66d", "#8ccfc3", "#d9a8f0", "#8db8f5"];

export function TeamCard({
  team,
  index,
  onSelect,
  onRemove
}: {
  team: string;
  index: number;
  onSelect: () => void;
  onRemove: () => void;
}) {
  const initials = team
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part.charAt(0))
    .join("")
    .toUpperCase();

  return (
    <article className="team-card" style={{ "--team-accent": accents[index % accents.length] } as CSSProperties}>
      <button className="team-card-main" type="button" onClick={onSelect} aria-label={`Open ${team}`}>
        <span className="team-crest">{initials}</span>
        <span className="team-card-copy">
          <strong>{team}</strong>
          <span>View matchday</span>
        </span>
        <ArrowUpRight size={18} className="team-arrow" />
      </button>
      <button
        className="icon-button team-remove"
        type="button"
        onClick={onRemove}
        aria-label={`Remove ${team}`}
        title={`Remove ${team}`}
      >
        <Trash2 size={16} />
      </button>
    </article>
  );
}
