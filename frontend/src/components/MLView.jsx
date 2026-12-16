// The ML page: how the model is doing, and the controls to refresh data, retrain and rescore.
import ModelsView from "./ModelsView.jsx";
import PipelineView from "./PipelineView.jsx";

const SECTIONS = [["models", "Models"], ["pipeline", "Pipeline"]];

export default function MLView({ section, goTo, onChanged }) {
  const active = SECTIONS.some(([k]) => k === section) ? section : "models";
  return (
    <>
      <div className="toolbar between">
        <h2 className="title">Machine learning</h2>
        <div className="seg">
          {SECTIONS.map(([k, label]) => (
            <button key={k} className={k === active ? "active" : ""} onClick={() => goTo(k)}>{label}</button>
          ))}
        </div>
      </div>
      {active === "models" ? <ModelsView /> : <PipelineView onChanged={onChanged} />}
    </>
  );
}
