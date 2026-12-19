import { useState, type FormEvent } from "react";
import { X } from "lucide-react";

export function AddTeamDialog({
  open,
  onClose,
  onAdd
}: {
  open: boolean;
  onClose: () => void;
  onAdd: (name: string) => boolean;
}) {
  const [name, setName] = useState("");
  const [error, setError] = useState("");

  if (!open) return null;

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const added = onAdd(name);
    if (added) {
      setName("");
      setError("");
      onClose();
    } else {
      setError(name.trim() ? "That team is already saved." : "Enter a team name.");
    }
  }

  return (
    <div className="dialog-backdrop" role="presentation" onMouseDown={(event) => {
      if (event.target === event.currentTarget) onClose();
    }}>
      <section className="add-dialog" role="dialog" aria-modal="true" aria-labelledby="add-team-title">
        <div className="dialog-heading">
          <div>
            <span className="eyebrow">YOUR WATCHLIST</span>
            <h2 id="add-team-title">Add a team</h2>
          </div>
          <button type="button" className="icon-button" aria-label="Close dialog" onClick={onClose}><X size={19} /></button>
        </div>
        <form onSubmit={submit}>
          <label htmlFor="team-name">Team name</label>
          <input
            id="team-name"
            autoFocus
            value={name}
            onChange={(event) => { setName(event.target.value); setError(""); }}
            placeholder="e.g. FC Porto"
            maxLength={70}
          />
          {error && <p className="form-error" role="alert">{error}</p>}
          <button className="primary-button dialog-submit" type="submit">Add to my teams</button>
        </form>
      </section>
    </div>
  );
}
