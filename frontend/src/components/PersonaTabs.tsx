import { Persona } from "../types/api";

interface PersonaTabsProps {
  selected: Persona;
  onSelect: (persona: Persona) => void;
}

const PERSONA_LABELS: Record<Persona, { title: string; subtitle: string }> = {
  smb: { title: "SMB", subtitle: "Local business" },
  influencer: { title: "Influencer", subtitle: "Creator growth" },
  studio: { title: "Studio", subtitle: "Creative agency" },
  scaleup: { title: "Scale-up", subtitle: "Growth team" },
};

export function PersonaTabs({ selected, onSelect }: PersonaTabsProps) {
  return (
    <div className="persona-tabs">
      {(Object.keys(PERSONA_LABELS) as Persona[]).map((persona) => {
        const data = PERSONA_LABELS[persona];
        return (
          <button
            type="button"
            key={persona}
            className={`persona-tab ${selected === persona ? "active" : ""}`}
            onClick={() => onSelect(persona)}
          >
            <span>{data.title}</span>
            <small>{data.subtitle}</small>
          </button>
        );
      })}
    </div>
  );
}
