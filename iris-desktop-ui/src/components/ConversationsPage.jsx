
import { useCallback, useEffect, useState } from "react";
import {
  Archive,
  Clock3,
  LoaderCircle,
  MessageSquare,
  Pencil,
  Plus,
  Search,
  RefreshCw,
} from "lucide-react";

import {
  createConversation,
  getConversations,
  searchConversations,
  renameConversation,
  archiveConversation,
} from "../services/irisBridge";

function formatDate(value) {
  if (!value) return "Unknown date";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return "Unknown date";

  return new Intl.DateTimeFormat("en-KE", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

function ConversationsPage({ onOpenConversation }) {
  const [conversations, setConversations] = useState([]);
  const [query, setQuery] = useState("");
  const [includeArchived, setIncludeArchived] = useState(false);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState("");
  const [busyId, setBusyId] = useState(null);

  const loadConversations = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const result = await getConversations({
        includeArchived,
        limit: 200,
      });

      if (!result?.ok || !Array.isArray(result.conversations)) {
        throw new Error("IRIS returned an invalid conversation list.");
      }

      setConversations(result.conversations);
    } catch (requestError) {
      setError(
        requestError?.message || "Could not load conversations.",
      );
    } finally {
      setLoading(false);
    }
  }, [includeArchived]);

  useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  useEffect(() => {
    const trimmedQuery = query.trim();

    if (!trimmedQuery) {
      loadConversations();
      return undefined;
    }

    let cancelled = false;

    const timer = window.setTimeout(async () => {
      setLoading(true);
      setError("");

      try {
        const result = await searchConversations(trimmedQuery, 100);

        if (cancelled) return;

        if (!result?.ok || !Array.isArray(result.conversations)) {
          throw new Error("IRIS returned invalid search results.");
        }

        setConversations(result.conversations);
      } catch (requestError) {
        if (!cancelled) {
          setError(
            requestError?.message || "Conversation search failed.",
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }, 300);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [query, loadConversations]);

  const handleCreate = async () => {
    if (creating) return;

    setCreating(true);
    setError("");

    try {
      const result = await createConversation();

      if (!result?.ok || !result.conversation?.id) {
        throw new Error("IRIS could not create a conversation.");
      }

      onOpenConversation(result.conversation.id);
    } catch (requestError) {
      setError(
        requestError?.message || "Could not create a conversation.",
      );
    } finally {
      setCreating(false);
    }
  };

  const handleRename = async (conversation) => {
    const title = window.prompt(
      "Enter a new conversation title:",
      conversation.title || "",
    );

    if (title === null) return;

    const trimmedTitle = title.trim();

    if (!trimmedTitle) {
      setError("Conversation title cannot be empty.");
      return;
    }

    if (trimmedTitle.length > 120) {
      setError("Conversation title cannot exceed 120 characters.");
      return;
    }

    setBusyId(conversation.id);
    setError("");

    try {
      const result = await renameConversation(
        conversation.id,
        trimmedTitle,
      );

      if (!result?.ok) {
        throw new Error("IRIS could not rename this conversation.");
      }

      await loadConversations();
    } catch (requestError) {
      setError(requestError?.message || "Rename failed.");
    } finally {
      setBusyId(null);
    }
  };

  const handleArchive = async (conversation) => {
    const confirmed = window.confirm(
      `Archive "${conversation.title}"? You can still view archived conversations.`,
    );

    if (!confirmed) return;

    setBusyId(conversation.id);
    setError("");

    try {
      const result = await archiveConversation(conversation.id);

      if (!result?.ok) {
        throw new Error("IRIS could not archive this conversation.");
      }

      await loadConversations();
    } catch (requestError) {
      setError(requestError?.message || "Archive failed.");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <section className="overflow-hidden rounded-2xl border border-white/[0.07] bg-[#0C1421]">
      <div className="flex flex-col gap-4 border-b border-white/[0.07] p-5 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <MessageSquare size={17} className="text-cyan-400" />
            <h2 className="text-sm font-semibold text-white">
              Conversation history
            </h2>
          </div>

          <p className="mt-1 text-xs text-slate-500">
            Resume previous discussions with their saved message history.
          </p>
        </div>

        <button
          type="button"
          onClick={handleCreate}
          disabled={creating}
          className="inline-flex items-center justify-center gap-2 rounded-lg border border-cyan-400/30 bg-cyan-400/10 px-4 py-2.5 text-xs font-semibold text-cyan-300 transition hover:bg-cyan-400/15 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {creating ? (
            <LoaderCircle size={15} className="animate-spin" />
          ) : (
            <Plus size={15} />
          )}
          New conversation
        </button>
      </div>

      <div className="flex flex-col gap-3 border-b border-white/[0.06] p-4 sm:flex-row sm:items-center">
        <div className="relative min-w-0 flex-1">
          <Search
            size={15}
            className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500"
          />

          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search conversations..."
            className="w-full rounded-lg border border-white/[0.08] bg-[#080E18] py-2.5 pl-9 pr-3 text-xs text-white outline-none transition placeholder:text-slate-600 focus:border-cyan-400/40"
          />
        </div>

        <button
          type="button"
          onClick={() => setIncludeArchived((value) => !value)}
          className={`rounded-lg border px-3 py-2.5 text-xs transition ${
            includeArchived
              ? "border-amber-400/30 bg-amber-400/10 text-amber-300"
              : "border-white/[0.08] text-slate-400 hover:bg-white/[0.04]"
          }`}
        >
          {includeArchived ? "Showing archived" : "Include archived"}
        </button>

        <button
          type="button"
          onClick={loadConversations}
          disabled={loading}
          aria-label="Refresh conversations"
          className="flex items-center justify-center rounded-lg border border-white/[0.08] p-2.5 text-slate-400 transition hover:bg-white/[0.04] disabled:opacity-50"
        >
          <RefreshCw
            size={15}
            className={loading ? "animate-spin" : ""}
          />
        </button>
      </div>

      {error && (
        <div className="mx-4 mt-4 rounded-lg border border-red-400/20 bg-red-400/[0.06] px-3 py-2 text-xs text-red-300">
          {error}
        </div>
      )}

      <div className="min-h-[300px] p-3 sm:p-4">
        {loading ? (
          <div className="flex min-h-[260px] items-center justify-center gap-3 text-xs text-slate-500">
            <LoaderCircle size={17} className="animate-spin text-cyan-400" />
            Loading conversations...
          </div>
        ) : conversations.length === 0 ? (
          <div className="flex min-h-[260px] flex-col items-center justify-center text-center">
            <MessageSquare size={28} className="text-slate-600" />

            <p className="mt-4 text-sm font-medium text-slate-300">
              {query.trim()
                ? "No matching conversations"
                : "No conversations yet"}
            </p>

            <p className="mt-1 max-w-sm text-xs leading-relaxed text-slate-500">
              {query.trim()
                ? "Try a different search phrase."
                : "Start a conversation. IRIS will save the discussion so you can return to it later."}
            </p>
          </div>
        ) : (
          <div className="space-y-2">
            {conversations.map((conversation) => {
              const archived = conversation.status === "archived";
              const busy = busyId === conversation.id;

              return (
                <article
                  key={conversation.id}
                  className="group flex flex-col gap-3 rounded-xl border border-white/[0.06] bg-[#080E18]/70 p-4 transition hover:border-cyan-400/20 hover:bg-white/[0.025] sm:flex-row sm:items-center"
                >
                  <button
                    type="button"
                    onClick={() => onOpenConversation(conversation.id)}
                    className="flex min-w-0 flex-1 items-start gap-3 text-left"
                  >
                    <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-cyan-400/15 bg-cyan-400/[0.07]">
                      <MessageSquare size={16} className="text-cyan-300" />
                    </div>

                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="truncate text-sm font-medium text-slate-200">
                          {conversation.title || "New conversation"}
                        </h3>

                        {archived && (
                          <span className="rounded-full border border-amber-400/20 bg-amber-400/[0.06] px-2 py-0.5 text-[9px] text-amber-300">
                            ARCHIVED
                          </span>
                        )}
                      </div>

                      <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-[10px] text-slate-500">
                        <span className="inline-flex items-center gap-1">
                          <Clock3 size={11} />
                          {formatDate(conversation.updated_at)}
                        </span>

                        <span>
                          {conversation.message_count ?? 0} messages
                        </span>
                      </div>

                      {conversation.summary && (
                        <p className="mt-2 line-clamp-2 text-xs leading-relaxed text-slate-500">
                          {conversation.summary}
                        </p>
                      )}
                    </div>
                  </button>

                  <div className="flex shrink-0 items-center gap-2">
                    <button
                      type="button"
                      onClick={() => handleRename(conversation)}
                      disabled={busy || archived}
                      title="Rename conversation"
                      aria-label="Rename conversation"
                      className="rounded-lg border border-white/[0.07] p-2 text-slate-500 transition hover:border-cyan-400/20 hover:text-cyan-300 disabled:cursor-not-allowed disabled:opacity-30"
                    >
                      <Pencil size={14} />
                    </button>

                    {!archived && (
                      <button
                        type="button"
                        onClick={() => handleArchive(conversation)}
                        disabled={busy}
                        title="Archive conversation"
                        aria-label="Archive conversation"
                        className="rounded-lg border border-white/[0.07] p-2 text-slate-500 transition hover:border-amber-400/20 hover:text-amber-300 disabled:opacity-30"
                      >
                        {busy ? (
                          <LoaderCircle size={14} className="animate-spin" />
                        ) : (
                          <Archive size={14} />
                        )}
                      </button>
                    )}

                    <button
                      type="button"
                      onClick={() => onOpenConversation(conversation.id)}
                      className="rounded-lg border border-cyan-400/15 bg-cyan-400/[0.06] px-3 py-2 text-[10px] font-semibold text-cyan-300 transition hover:bg-cyan-400/10"
                    >
                      Open
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </div>
    </section>
  );
}

export default ConversationsPage;
