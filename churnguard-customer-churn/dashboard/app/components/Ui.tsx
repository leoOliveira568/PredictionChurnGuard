import type { ReactNode } from "react";

export function PageHeader({ eyebrow, title, description, action }: { eyebrow: string; title: string; description: string; action?: ReactNode }) {
  return (
    <header className="page-header">
      <div><p className="eyebrow">{eyebrow}</p><h1>{title}</h1><p>{description}</p></div>
      {action && <div className="page-action">{action}</div>}
    </header>
  );
}

export function LoadingState({ error }: { error?: string | null }) {
  return <div className="loading-state"><span /><strong>{error ? "Não foi possível carregar os dados" : "Preparando a análise"}</strong><p>{error ?? "Lendo os artefatos gerados pelos pipelines Python."}</p></div>;
}

export function Kpi({ label, value, detail, tone = "default" }: { label: string; value: string; detail: string; tone?: "default" | "coral" | "green" | "dark" }) {
  return <article className={`metric-card ${tone}`}><span>{label}</span><strong>{value}</strong><small>{detail}</small></article>;
}

export function InfoNote({ children }: { children: ReactNode }) {
  return <div className="info-note"><b>i</b><p>{children}</p></div>;
}
