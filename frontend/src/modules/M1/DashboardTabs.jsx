import {
  LayoutDashboard,
  CalendarDays,
  SquarePlus,
  Users,
  Bell,
} from "lucide-react";

const tabs = [
  {
    id: "home",
    label: "Vue d'ensemble",
    icon: LayoutDashboard,
  },
  {
    id: "events",
    label: "Mes événements",
    icon: CalendarDays,
  },
  {
    id: "create",
    label: "Créer un événement",
    icon: SquarePlus,
  },
  {
    id: "committee",
    label: "Comité scientifique",
    icon: Users,
  },
  {
    id: "notifications",
    label: "Notifications",
    icon: Bell,
  },
];

export default function DashboardTabs({
  page,
  setPage,
  saving = false,
}) {
  return (
    <nav
      className="scientia-dashboard-tabs"
      aria-label="Navigation des manifestations"
    >
      {tabs.map(({ id, label, icon: Icon }) => (
        <button
          key={id}
          type="button"
          className={
            `scientia-dashboard-tab${page === id ? " is-active" : ""}`
          }
          aria-current={page === id ? "page" : undefined}
          disabled={saving}
          onClick={() => setPage(id)}
        >
          <Icon size={18} aria-hidden="true" />
          <span>{label}</span>
        </button>
      ))}
    </nav>
  );
}