// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The frame of every screen: the top bar (product, « À jour », today's AI cost, « Assistant », the PO), the
// navigation, and the assistant's drawer, a column of its own on the right (M23, HLD-074). While the drawer is
// open, a screen's right-hand panel steps aside (one CSS rule) and comes back when it closes.
// Normal is silent: the scheduler's details sit behind the « À jour » hover and turn loud only when late
// or failing (plan, principle 7). Screens of the next step show in the navigation, not yet clickable.
import { useState, type ReactNode } from "react";
import { NavLink, Outlet } from "react-router";

import { useOverview } from "../api/queries";
import type { Overview } from "../api/types";
import { formatUsd, relativeTime } from "../lib/format";
import { CHANNEL } from "../lib/labels";
import { AssistantDrawer } from "./AssistantDrawer";
import { Icon } from "./Icon";

export function Shell() {
  const overview = useOverview().data;
  const [assistantOpen, setAssistantOpen] = useState(false);
  return (
    <div className="app">
      <TopBar overview={overview} assistantOpen={assistantOpen} onAssistant={() => setAssistantOpen((open) => !open)} />
      <div className={assistantOpen ? "body assistant-open" : "body"}>
        <Navigation newFeedbacks={overview?.figures.new_feedbacks ?? 0} />
        <Outlet />
        <AssistantDrawer open={assistantOpen} onClose={() => setAssistantOpen(false)} />
      </div>
    </div>
  );
}

function TopBar({
  overview,
  assistantOpen,
  onAssistant,
}: {
  overview: Overview | undefined;
  assistantOpen: boolean;
  onAssistant: () => void;
}) {
  const product = overview?.workspace.product ?? "";
  const poName = overview?.workspace.po_name ?? "";
  return (
    <header className="top">
      <NavLink className="brand" to="/">
        <span className="mark">PO</span>PO Partner
      </NavLink>
      {product && <span className="ws">{product}</span>}
      {overview && <Freshness overview={overview} />}
      {overview && (
        <span className="costchip" title="Coût des appels à Claude depuis minuit (UTC) · détail au Suivi IA, prochaine étape">
          <Icon name="pulse" />
          <span>IA aujourd'hui</span>
          <span className="mono">{formatUsd(overview.cost_today_usd)}</span>
        </span>
      )}
      <button className="btn btn-ai" type="button" aria-expanded={assistantOpen} onClick={onAssistant}>
        <Icon name="spark" />
        Assistant
      </button>
      {poName && (
        <span className="who">
          <span className="avatar">{poName.slice(0, 1)}</span>
          {poName} · PO
        </span>
      )}
    </header>
  );
}

function Freshness({ overview }: { overview: Overview }) {
  const { scheduler } = overview;
  const now = new Date();
  const failed = scheduler.last_run_status === "failed";
  const state = scheduler.stale ? "late" : failed ? "failed" : "";
  const label = scheduler.stale ? "En retard" : failed ? "Dernier passage en échec" : "À jour";
  const channels = scheduler.sources.map((source) => CHANNEL[source]?.source ?? source).join(", ");
  let title = "Planificateur : aucun passage encore";
  if (scheduler.last_run_at) {
    const next = new Date(scheduler.last_run_at).getTime() + scheduler.interval_seconds * 1000;
    const inSeconds = Math.max(0, Math.round((next - now.getTime()) / 1000));
    title = `Planificateur : dernier passage ${relativeTime(scheduler.last_run_at, now)}, prochain dans ${inSeconds} s`;
  }
  return (
    <span className="live" role="status" title={`${title} · canaux lus : ${channels || "aucun"}`}>
      <span className={`dot ${state}`} />
      <span>{label}</span>
    </span>
  );
}

function Navigation({ newFeedbacks }: { newFeedbacks: number }) {
  return (
    <nav className="nav" aria-label="Navigation principale">
      <NavLink to="/" end>
        <Icon name="grid" />
        Tableau de bord
      </NavLink>
      <Soon icon={<Icon name="inbox" />} label="Feedbacks" badge={newFeedbacks || undefined} />
      <NavLink to="/backlog">
        <Icon name="list" />
        Backlog
      </NavLink>
      <div className="sep" />
      <Soon icon={<Icon name="sliders" />} label="Administration" />
    </nav>
  );
}

function Soon({ icon, label, badge }: { icon: ReactNode; label: string; badge?: number }) {
  return (
    <span className="soon" aria-disabled="true" title="Écran de la prochaine étape">
      {icon}
      {label}
      {badge !== undefined && <span className="badge">{badge}</span>}
    </span>
  );
}
