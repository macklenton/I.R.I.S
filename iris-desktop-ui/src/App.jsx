
import { useCallback, useEffect, useState } from "react";

import Sidebar from "./components/Sidebar";
import Header from "./components/Header";
import AssistantPanel from "./components/AssistantPanel";
import ConversationsPage from "./components/ConversationsPage";
import QuickActions from "./components/QuickActions";
import SystemIntelligence from "./components/SystemIntelligence";
import RecentActivity from "./components/RecentActivity";

import { checkIrisHealth } from "./services/irisBridge";

const PAGES = {
  assistant: {
    title: "IRIS COMMAND CENTRE",
    description: "Your personal intelligence system.",
  },
  conversations: {
    title: "CONVERSATIONS",
    description: "Your assistant conversation history.",
  },
  memory: {
    title: "MEMORY CENTRE",
    description: "Manage your personal knowledge and stored context.",
  },
  files: {
    title: "FILE EXPLORER",
    description: "Explore and search your local workspace.",
  },
  applications: {
    title: "APPLICATIONS",
    description: "Your Windows application workspace.",
  },
  automation: {
    title: "AUTOMATION",
    description: "Manage planned tasks and workflows.",
  },
  system: {
    title: "SYSTEM MONITOR",
    description: "Monitor your computer and IRIS runtime.",
  },
  settings: {
    title: "SETTINGS",
    description: "Configure your IRIS environment.",
  },
};

function App() {
  const [activePage, setActivePage] = useState("assistant");
  const [activeConversationId, setActiveConversationId] = useState(null);
  const [activities, setActivities] = useState([]);
  const [bridgeStatus, setBridgeStatus] = useState("checking");

  const currentPage = PAGES[activePage] || PAGES.assistant;

  const recordActivity = useCallback((title, description) => {
    const activity = {
      id: `${Date.now()}-${Math.random()}`,
      title,
      description,
      time: new Intl.DateTimeFormat("en-KE", {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      }).format(new Date()),
    };

    setActivities((previous) => [activity, ...previous].slice(0, 20));
  }, []);

  useEffect(() => {
    let isMounted = true;

    const verifyConnection = async () => {
      try {
        const response = await checkIrisHealth();

        if (isMounted) {
          setBridgeStatus(response.ok ? "online" : "offline");
        }
      } catch {
        if (isMounted) {
          setBridgeStatus("offline");
        }
      }
    };

    verifyConnection();

    const interval = window.setInterval(verifyConnection, 15000);

    return () => {
      isMounted = false;
      window.clearInterval(interval);
    };
  }, []);

  const handleNavigate = useCallback((page) => {
    if (!PAGES[page]) return;

    setActivePage(page);

    if (page !== activePage) {
      recordActivity(
        "Dashboard navigation",
        `Opened the ${PAGES[page].title} section.`,
      );
    }
  }, [activePage, recordActivity]);

  const handleOpenConversation = useCallback((conversationId) => {
    setActiveConversationId(Number(conversationId));
    setActivePage("assistant");

    recordActivity(
      "Conversation opened",
      `Resumed conversation #${conversationId}.`,
    );
  }, [recordActivity]);

  const handleQuickAction = (action) => {
    recordActivity(
      "Quick action selected",
      `${action.title} was selected. This action is not connected to the Python runtime yet.`,
    );
  };

  return (
    <div className="flex h-screen min-h-[600px] overflow-hidden bg-[#060A12] text-[#E8F1FA]">
      <Sidebar
        activePage={activePage}
        onNavigate={handleNavigate}
      />

      <main className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <Header
          activePage={activePage}
          onNavigate={handleNavigate}
          bridgeStatus={bridgeStatus}
        />

        <section className="flex-1 overflow-y-auto p-5 lg:p-8">
          <div className="mb-7">
            <p className="mb-2 font-mono text-[10px] tracking-[0.2em] text-cyan-400">
              IRIS / WORKSPACE / {activePage.toUpperCase()}
            </p>

            <h1 className="font-display text-2xl font-semibold tracking-wide text-white">
              {currentPage.title}
            </h1>

            <p className="mt-2 text-sm text-slate-500">
              {currentPage.description}
            </p>
          </div>

          {activePage === "assistant" ? (
            <div className="grid grid-cols-1 items-start gap-5 2xl:grid-cols-12">
              <div className="min-w-0 space-y-5 2xl:col-span-8">
                <AssistantPanel
                  conversationId={activeConversationId}
                  onConversationChange={setActiveConversationId}
                  onActivity={recordActivity}
                />

                <QuickActions onSelectAction={handleQuickAction} />
              </div>

              <aside className="min-w-0 space-y-5 2xl:col-span-4">
                <SystemIntelligence />

                <RecentActivity activities={activities} />
              </aside>
            </div>
          ) : activePage === "conversations" ? (
            <ConversationsPage
              onOpenConversation={handleOpenConversation}
            />
          ) : (
            <div className="flex min-h-[320px] flex-col items-center justify-center rounded-2xl border border-white/[0.07] bg-[#0C1421] p-8 text-center">
              <h2 className="font-display text-lg font-semibold text-white">
                {currentPage.title}
              </h2>

              <p className="mt-2 text-sm text-slate-500">
                This section is under development.
              </p>
            </div>
          )}
        </section>

        <footer className="flex h-9 shrink-0 items-center justify-between border-t border-white/[0.06] px-6 text-[10px] text-slate-600">
          <span>
            IRIS - INTEGRATED REASONING &amp; INTELLIGENCE SYSTEM
          </span>

          <span className="font-mono">
            LOCAL UI · V0.1.0
          </span>
        </footer>
      </main>
    </div>
  );
}

export default App;
