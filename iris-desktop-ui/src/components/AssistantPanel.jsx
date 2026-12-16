import { useEffect, useRef, useState } from "react";
import {
  ArrowUp,
  Mic,
  Radio,
  Sparkles,
  BookOpen,
  Search,
  Code2,
  LoaderCircle,
  AlertCircle,
  RotateCcw,
  Clock3,
  ExternalLink,
  ChevronDown,
  ShieldCheck,
  CheckCircle2,
  FolderOpen,
  FileText,
} from "lucide-react";

import NeuralSphere from "./NeuralSphere";

import {
  researchWithScout,
  searchWithScout,
  researchProgrammingWithScout,
  listFoldersWithScout,
  searchLocalFilesWithScout,
  searchLocalFoldersWithScout,
  openLocalPath,
  openChrome,
} from "../services/irisBridge";
const MODES = [
  {
    id: "research",
    label: "Research",
    description: "Deep investigation and evidence gathering",
    icon: BookOpen,
  },
  {
    id: "search",
    label: "Search",
    description: "Find information across the web",
    icon: Search,
  },
  {
    id: "programming",
    label: "Programming",
    description: "Technical research and documentation",
    icon: Code2,
  },
];

const REQUEST_HANDLERS = {
  research: researchWithScout,
  search: searchWithScout,
  programming: researchProgrammingWithScout,

  local_folders: () => listFoldersWithScout(200),
  local_files: searchLocalFilesWithScout,
  local_folder_search: searchLocalFoldersWithScout,
};

function classifyLocalRequest(query) {
  const normalised = query
    .toLowerCase()
    .replace(/[?!.,]/g, "")
    .trim();

  const isAction = /\b(find|search|locate|show|list|display|open)\b/.test(
    normalised,
  );

  if (!isAction) return null;

  const mentionsFolders = /\b(folders?|directories)\b/.test(normalised);
  const mentionsFiles = /\b(files?|documents?)\b/.test(normalised);

  const requestsAllFolders =
    /\b(all|my|every)\b/.test(normalised) && mentionsFolders;

  if (requestsAllFolders) {
    return "local_folders";
  }

  if (mentionsFolders) {
    return "local_folder_search";
  }

  if (mentionsFiles) {
    return "local_files";
  }

  // A general "find X" request defaults to local file discovery.
  if (/^(find|locate)\b/.test(normalised)) {
    return "local_files";
  }

  return null;
}

function extractLocalSearchTerm(query) {
  return query
    .trim()
    .replace(
      /^(find|search\s+for|search|locate|show\s+me|show|list|display|open)\s+/i,
      "",
    )
    .replace(/^(my|all|every)\s+/i, "")
    .replace(/^(folders?|directories|files?|documents?)\s+/i, "")
    .replace(/\s+(folders?|directories|files?|documents?)$/i, "")
    .trim()
    .replace(/^["']|["']$/g, "");
}

const INITIAL_MESSAGE = {
  id: "welcome",
  role: "assistant",
  text: "Your IRIS intelligence system is ready. Scout is connected to the Python runtime. What would you like to investigate?",
  operation: null,
  timestamp: new Date().toISOString(),
};

function formatTimestamp(timestamp) {
  if (!timestamp) return "";

  const date = new Date(timestamp);

  if (Number.isNaN(date.getTime())) return "";

  return date.toLocaleString("en-KE", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function isSectionHeading(line) {
  const value = line.trim();

  if (!value || value.length > 85) return false;

  if (/^[=\-_]{3,}$/.test(value)) return false;

  return /^[A-Z][A-Z0-9\s&—:()/-]+$/.test(value) && /[A-Z]/.test(value);
}

function splitReportSections(text) {
  const lines = String(text || "").split("\n");
  const sections = [];
  let current = {
    heading: "",
    lines: [],
  };

  lines.forEach((line) => {
    const trimmed = line.trim();

    if (/^[=\-_]{3,}$/.test(trimmed)) return;

    if (isSectionHeading(trimmed)) {
      if (current.heading || current.lines.length) {
        sections.push(current);
      }

      current = {
        heading: trimmed,
        lines: [],
      };

      return;
    }

    current.lines.push(line);
  });

  if (current.heading || current.lines.length) {
    sections.push(current);
  }

  return sections;
}

function renderLinkedText(text) {
  const urlPattern = /(https?:\/\/[^\s<>"']+)/gi;
  const parts = String(text).split(urlPattern);

  return parts.map((part, index) => {
    if (!/^https?:\/\//i.test(part)) {
      return <span key={index}>{part}</span>;
    }

    const trailing = part.match(/[.,;:!?)}\]]+$/)?.[0] || "";
    const url = trailing ? part.slice(0, -trailing.length) : part;

    try {
      const parsed = new URL(url);

      if (!["http:", "https:"].includes(parsed.protocol)) {
        return <span key={index}>{part}</span>;
      }

      return (
        <span key={index}>
          <a
            href={url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex max-w-full items-center gap-1 break-all text-cyan-300 underline decoration-cyan-400/30 underline-offset-4 transition hover:text-cyan-200 hover:decoration-cyan-300"
          >
            {url}
            <ExternalLink size={11} className="shrink-0" />
          </a>
          {trailing}
        </span>
      );
    } catch {
      return <span key={index}>{part}</span>;
    }
  });
}

function ReportLine({ line }) {
  const trimmed = line.trim();

  if (!trimmed) {
    return <div className="h-2" />;
  }

  if (/^(SOURCE|RESULT)\s+\d+/i.test(trimmed)) {
    return (
      <div className="mb-2 mt-4 flex items-center gap-2">
        <span className="rounded-md border border-cyan-400/20 bg-cyan-400/[0.07] px-2 py-1 font-mono text-[9px] font-semibold tracking-wider text-cyan-300">
          {trimmed}
        </span>
      </div>
    );
  }

  const labelMatch = trimmed.match(/^([A-Za-z][A-Za-z0-9 _/-]{1,35}):\s*(.*)$/);

  if (labelMatch && !/^https?:\/\//i.test(labelMatch[1])) {
    return (
      <p className="break-words text-[12px] leading-6 text-slate-300">
        <span className="font-medium text-slate-400">{labelMatch[1]}:</span>{" "}
        {renderLinkedText(labelMatch[2])}
      </p>
    );
  }

  if (/^[-*]\s/.test(trimmed)) {
    return (
      <div className="flex gap-2 text-[12px] leading-6 text-slate-300">
        <span className="mt-0.5 text-cyan-400">•</span>
        <p className="min-w-0 break-words">
          {renderLinkedText(trimmed.replace(/^[-*]\s/, ""))}
        </p>
      </div>
    );
  }

  return (
    <p className="break-words text-[12px] leading-6 text-slate-300">
      {renderLinkedText(line)}
    </p>
  );
}

function ReportContent({ text }) {
  const sections = splitReportSections(text);

  return (
    <div className="space-y-4">
      {sections.map((section, index) => {
        const isExtractedEvidence =
          /EXTRACTED.*EVIDENCE|EXTRACTED.*CONTENT|PAGE CONTENT/i.test(
            section.heading,
          );

        const isSourceList = /SOURCE LIST|RANKED SOURCES|SEARCH SOURCES/i.test(
          section.heading,
        );

        const content = (
          <div className="space-y-1">
            {section.lines.map((line, lineIndex) => (
              <ReportLine key={`${index}-${lineIndex}`} line={line} />
            ))}
          </div>
        );

        if (isExtractedEvidence || isSourceList) {
          return (
            <details
              key={index}
              className="group overflow-hidden rounded-xl border border-white/[0.07] bg-[#080F1A]/80"
              open={false}
            >
              <summary className="flex cursor-pointer list-none items-center justify-between gap-3 px-4 py-3 transition hover:bg-white/[0.025]">
                <span className="flex min-w-0 items-center gap-2 text-[10px] font-semibold tracking-[0.13em] text-cyan-300">
                  {isExtractedEvidence ? (
                    <BookOpen size={13} />
                  ) : (
                    <Search size={13} />
                  )}
                  <span className="truncate">{section.heading}</span>
                </span>

                <ChevronDown
                  size={15}
                  className="shrink-0 text-slate-500 transition group-open:rotate-180"
                />
              </summary>

              <div className="border-t border-white/[0.06] px-4 py-3">
                {content}
              </div>
            </details>
          );
        }

        return (
          <section key={index}>
            {section.heading && (
              <h4 className="mb-2 border-l-2 border-cyan-400/60 pl-3 text-[10px] font-bold tracking-[0.15em] text-cyan-300">
                {section.heading}
              </h4>
            )}

            {content}
          </section>
        );
      })}
    </div>
  );
}
function MessageCard({ message, onRetry, retrying, onOpen, openingPath }) {
  const isUser = message.role === "user";
  const isError = message.isError;

  return (
    <article
      className={`group relative min-w-0 rounded-2xl border p-4 sm:p-5 ${
        isUser
          ? "ml-3 border-cyan-400/15 bg-cyan-400/[0.055] sm:ml-10"
          : isError
            ? "mr-3 border-amber-400/20 bg-amber-400/[0.045] sm:mr-8"
            : "mr-3 border-white/[0.07] bg-[#101A29]/75 sm:mr-8"
      }`}
    >
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <div
            className={`flex h-7 w-7 items-center justify-center rounded-lg ${
              isUser
                ? "bg-cyan-400/10 text-cyan-300"
                : isError
                  ? "bg-amber-400/10 text-amber-300"
                  : "bg-cyan-400/10 text-cyan-300"
            }`}
          >
            {isUser ? (
              <Radio size={14} />
            ) : isError ? (
              <AlertCircle size={14} />
            ) : (
              <Sparkles size={14} />
            )}
          </div>

          <div>
            <p
              className={`text-[10px] font-bold tracking-[0.16em] ${
                isUser
                  ? "text-cyan-300"
                  : isError
                    ? "text-amber-300"
                    : "text-slate-200"
              }`}
            >
              {isUser
                ? "YOU"
                : isError
                  ? "IRIS ERROR"
                  : message.agent === "operator"
                    ? "IRIS · OPERATOR"
                    : "IRIS · SCOUT"}
            </p>

            <p className="mt-0.5 text-[9px] text-slate-600">
              {isUser
                ? "Your request"
                : isError
                  ? "Request failed"
                  : message.agent === "operator"
                    ? "Controlled desktop action"
                    : "Intelligence response"}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {message.operation && (
            <span className="rounded-full border border-white/[0.07] bg-white/[0.03] px-2 py-1 text-[9px] uppercase tracking-wider text-slate-500">
              {message.operation}
            </span>
          )}

          {message.timestamp && (
            <span className="flex items-center gap-1 text-[9px] text-slate-600">
              <Clock3 size={10} />
              {formatTimestamp(message.timestamp)}
            </span>
          )}
        </div>
      </div>

      {isUser ? (
        <p className="whitespace-pre-wrap break-words text-[13px] leading-6 text-slate-200">
          {message.text}
        </p>
      ) : isError ? (
        <div>
          <p className="whitespace-pre-wrap break-words text-[12px] leading-6 text-amber-200">
            {message.text}
          </p>

          {message.query && message.operation && (
            <button
              type="button"
              onClick={() => onRetry(message)}
              disabled={retrying}
              className="mt-4 inline-flex items-center gap-2 rounded-lg border border-amber-300/20 bg-amber-300/[0.07] px-3 py-2 text-[10px] font-semibold text-amber-200 transition hover:bg-amber-300/[0.12] disabled:cursor-not-allowed disabled:opacity-50"
            >
              {retrying ? (
                <LoaderCircle size={13} className="animate-spin" />
              ) : (
                <RotateCcw size={13} />
              )}
              {retrying ? "RETRYING..." : "TRY AGAIN"}
            </button>
          )}
        </div>
      ) : (
        <div>
          <ReportContent text={message.text} />

          {message.matches?.length > 0 && (
            <div className="mt-5 space-y-2">
              <div className="flex items-center justify-between">
                <p className="text-[10px] font-bold tracking-wider text-slate-400">
                  SEARCH RESULTS
                </p>
                <span className="text-[9px] text-slate-600">
                  {message.matches.length} found
                </span>
              </div>

              {message.matches.map((match) => {
                const isOpening = openingPath === match.path;
                const Icon = match.kind === "folder" ? FolderOpen : FileText;

                return (
                  <div
                    key={match.path}
                    className="flex min-w-0 items-center justify-between gap-3 rounded-xl border border-white/[0.07] bg-[#080E18]/70 p-3"
                  >
                    <div className="flex min-w-0 items-center gap-3">
                      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-cyan-400/[0.08] text-cyan-300">
                        <Icon size={16} />
                      </div>

                      <div className="min-w-0">
                        <p className="truncate text-[12px] font-semibold text-slate-200">
                          {match.name}
                        </p>
                        <p
                          className="mt-1 break-all text-[9px] leading-4 text-slate-500"
                          title={match.path}
                        >
                          {match.path}
                        </p>
                      </div>
                    </div>

                    <button
                      type="button"
                      onClick={() => onOpen(message.id, match)}
                      disabled={Boolean(openingPath)}
                      className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-cyan-400/20 bg-cyan-400/[0.08] px-3 py-2 text-[10px] font-semibold text-cyan-200 transition hover:bg-cyan-400/[0.15] disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      {isOpening ? (
                        <LoaderCircle size={12} className="animate-spin" />
                      ) : (
                        <ExternalLink size={12} />
                      )}
                      {isOpening ? "OPENING" : "OPEN"}
                    </button>
                  </div>
                );
              })}
            </div>
          )}

          {message.actionStatus && (
            <p className="mt-3 text-[10px] text-cyan-300">
              {message.actionStatus}
            </p>
          )}
        </div>
      )}
    </article>
  );
}

function getChromeCommandTarget(query) {
  const match = query.trim().match(
    /^open\s+(?:google\s+)?chrome(?:\s+(.*))?$/i
  );

  if (!match) return null;

  return (match[1] || "").trim();
}
function AssistantPanel({ onActivity }) {
  const [command, setCommand] = useState("");
  const [mode, setMode] = useState("research");
  const [status, setStatus] = useState("idle");
  const [messages, setMessages] = useState([INITIAL_MESSAGE]);
  const [activeRequest, setActiveRequest] = useState(null);
  const [openingPath, setOpeningPath] = useState(null);

  const conversationRef = useRef(null);
  const inputRef = useRef(null);

  const isThinking = status === "thinking";

  useEffect(() => {
    const container = conversationRef.current;

    if (!container) return;

    container.scrollTo({
      top: container.scrollHeight,
      behavior: "smooth",
    });
  }, [messages, status]);

  const executeRequest = async ({
    query,
    operation,
    retryMessageId = null,
  }) => {
    const requestScout = REQUEST_HANDLERS[operation];

    if (!requestScout) return;

    setStatus("thinking");
    setActiveRequest({
      query,
      operation,
      retryMessageId,
    });

    if (retryMessageId) {
      setMessages((previous) =>
        previous.filter((message) => message.id !== retryMessageId),
      );
    }

    try {
      const requestQuery =
        operation === "local_files" || operation === "local_folder_search"
          ? extractLocalSearchTerm(query)
          : query;

      if (
        (operation === "local_files" || operation === "local_folder_search") &&
        !requestQuery
      ) {
        throw new Error("Please specify a file or folder name to search for.");
      }

      const response = await requestScout(requestQuery);

      if (!response?.ok || typeof response.result !== "string") {
        throw new Error(
          response?.detail ||
            "Scout returned an unexpected response. Please try again.",
        );
      }

      setMessages((previous) => [
        ...previous,
        {
          id: `assistant-${Date.now()}`,
          role: "assistant",
          text: response.result,
          matches: response.matches || [],
          operation: response.operation || operation,
          timestamp: response.timestamp || new Date().toISOString(),
        },
      ]);

      onActivity?.(
        `Scout ${operation}`,
        `Completed ${operation} request: ${query}`,
      );
    } catch (error) {
      const errorMessage =
        error?.message || "Something went wrong while contacting Scout.";

      setMessages((previous) => [
        ...previous,
        {
          id: `error-${Date.now()}`,
          role: "assistant",
          text: errorMessage,
          operation,
          isError: true,
          query,
          timestamp: new Date().toISOString(),
        },
      ]);

      onActivity?.("Scout request failed", errorMessage);
    } finally {
      setStatus("idle");
      setActiveRequest(null);
    }
  };
  const handleOpenPath = async (messageId, match) => {
    if (openingPath) return;

    setOpeningPath(match.path);

    try {
      const response = await openLocalPath(match.path, match.kind);

      if (!response?.ok) {
        throw new Error(
          response?.detail || "Operator could not open this item.",
        );
      }

      setMessages((previous) =>
        previous.map((message) =>
          message.id === messageId
            ? { ...message, actionStatus: response.result }
            : message,
        ),
      );

      onActivity?.("Operator opened item", response.result);
    } catch (error) {
      const errorMessage = error?.message || "Could not open this item.";

      setMessages((previous) =>
        previous.map((message) =>
          message.id === messageId
            ? { ...message, actionStatus: `Opening failed: ${errorMessage}` }
            : message,
        ),
      );

      onActivity?.("Operator action failed", errorMessage);
    } finally {
      setOpeningPath(null);
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();

    const query = command.trim();

    if (!query || isThinking) return;

    setCommand("");

    const chromeTarget = getChromeCommandTarget(query);

    const localOperation =
      chromeTarget === null ? classifyLocalRequest(query) : null;

    const operation =
      chromeTarget !== null ? "launch_chrome" : localOperation || mode;

    setMessages((previous) => [
      ...previous,
      {
        id: `user-${Date.now()}`,
        role: "user",
        text: query,
        operation,
        timestamp: new Date().toISOString(),
      },
    ]);

    // Explicit Chrome commands belong to Operator, not Scout.
    if (chromeTarget !== null) {
      setStatus("thinking");
      setActiveRequest({
        query,
        operation,
        retryMessageId: null,
      });

      try {
        const response = await openChrome(chromeTarget);

        if (!response?.ok) {
          throw new Error(
            response?.detail || "Operator could not launch Chrome.",
          );
        }

        setMessages((previous) => [
          ...previous,
          {
            id: `operator-${Date.now()}`,
            role: "assistant",
            agent: "operator",
            text: response.result,
            operation: response.operation,
            timestamp: response.timestamp || new Date().toISOString(),
          },
        ]);

        onActivity?.("Operator launched Chrome", response.result);
      } catch (error) {
        const errorMessage = error?.message || "Chrome could not be launched.";

        setMessages((previous) => [
          ...previous,
          {
            id: `operator-error-${Date.now()}`,
            role: "assistant",
            agent: "operator",
            text: errorMessage,
            operation: "launch_chrome",
            isError: true,
            timestamp: new Date().toISOString(),
          },
        ]);

        onActivity?.("Chrome launch failed", errorMessage);
      } finally {
        setStatus("idle");
        setActiveRequest(null);
      }

      return;
    }

    await executeRequest({
      query,
      operation,
    });
  };

  const handleRetry = async (message) => {
    if (isThinking || !message.query || !message.operation) return;

    await executeRequest({
      query: message.query,
      operation: message.operation,
      retryMessageId: message.id,
    });
  };

  const statusLabels = {
    idle: "SCOUT READY",
    thinking: "SCOUT PROCESSING",
  };

  const activeMode = MODES.find((item) => item.id === mode);

  return (
    <section className="relative isolate overflow-hidden rounded-2xl border border-cyan-400/[0.12] bg-[#0C1421] shadow-[0_20px_80px_rgba(0,0,0,0.22)]">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_50%_25%,rgba(0,217,255,0.07),transparent_65%)]" />

      <div className="relative px-4 pb-6 pt-5 sm:px-6 sm:pb-7 sm:pt-7">
        {/* Header */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="font-mono text-[9px] tracking-[0.22em] text-cyan-400">
              CENTRAL INTELLIGENCE
            </p>

            <h2 className="mt-1 font-display text-lg font-semibold text-white sm:text-xl">
              IRIS Interface
            </h2>

            <p className="mt-1 text-[10px] text-slate-500">
              Your personal intelligence workspace
            </p>
          </div>

          <div className="flex items-center gap-2 rounded-full border border-cyan-400/15 bg-cyan-400/[0.05] px-3 py-2">
            <Sparkles size={13} className="text-cyan-300" />
            <span className="text-[9px] font-semibold tracking-wider text-cyan-300">
              SCOUT AGENT
            </span>
          </div>
        </div>

        {/* Neural sphere */}
        <div className="relative mt-2">
          <NeuralSphere status={status} />
        </div>

        {/* Runtime status */}
        <div className="text-center">
          <div className="flex items-center justify-center gap-2">
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                isThinking ? "animate-pulse bg-blue-400" : "bg-cyan-400"
              }`}
            />

            <h3 className="font-display text-sm font-semibold tracking-[0.22em] text-cyan-200">
              {statusLabels[status]}
            </h3>
          </div>

          <p className="mt-2 text-[9px] tracking-[0.12em] text-slate-500">
            READ-ONLY INTELLIGENCE · EVIDENCE GATHERING
          </p>
        </div>

        {/* Conversation heading */}
        <div className="mb-3 mt-7 flex items-center justify-between gap-3">
          <div>
            <h3 className="text-xs font-semibold text-slate-200">
              Conversation
            </h3>
            <p className="mt-1 text-[9px] text-slate-600">
              Your requests and Scout's findings
            </p>
          </div>

          <div className="flex items-center gap-1.5 rounded-full border border-emerald-400/10 bg-emerald-400/[0.04] px-2.5 py-1.5">
            <ShieldCheck size={11} className="text-emerald-400" />
            <span className="text-[9px] text-emerald-300">READ ONLY</span>
          </div>
        </div>

        {/* Conversation */}
        <div
          ref={conversationRef}
          aria-live="polite"
          aria-label="IRIS conversation"
          className="scrollbar-thin flex max-h-[520px] min-h-[250px] flex-col gap-4 overflow-y-auto rounded-xl border border-white/[0.06] bg-[#080E18]/75 p-3 sm:p-4"
        >
          {messages.map((message) => (
            <MessageCard
              key={message.id}
              message={message}
              onRetry={handleRetry}
              retrying={
                isThinking && activeRequest?.retryMessageId === message.id
              }
              onOpen={handleOpenPath}
              openingPath={openingPath}
            />
          ))}

          {isThinking && (
            <div className="mr-3 rounded-2xl border border-cyan-400/15 bg-cyan-400/[0.045] p-4 sm:mr-8 sm:p-5">
              <div className="flex items-center gap-3">
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-cyan-400/10">
                  <LoaderCircle
                    size={16}
                    className="animate-spin text-cyan-300"
                  />
                </div>

                <div className="min-w-0">
                  <p className="text-[10px] font-bold tracking-[0.14em] text-cyan-300">
                    SCOUT IS WORKING
                  </p>

                  <p className="mt-1 break-words text-[11px] text-slate-400">
                    {activeRequest?.operation === "local_folders"
                      ? "Scanning your configured Windows folders..."
                      : activeRequest?.operation === "local_files"
                        ? "Searching your local files..."
                        : activeRequest?.operation === "local_folder_search"
                          ? "Searching your local folders..."
                          : activeRequest?.operation === "search"
                            ? "Searching for relevant information..."
                            : activeRequest?.operation === "programming"
                              ? "Locating technical documentation and evidence..."
                              : "Investigating your research question..."}
                  </p>
                </div>
              </div>

              <div className="mt-4 h-1 overflow-hidden rounded-full bg-white/[0.05]">
                <div className="h-full w-1/3 animate-pulse rounded-full bg-cyan-400/70" />
              </div>

              <p className="mt-2 text-[9px] text-slate-600">
                This may take a little while. Please keep IRIS running.
              </p>
            </div>
          )}

          <div />
        </div>

        {/* Mode selector */}
        <div className="mt-5">
          <div className="mb-2 flex items-center justify-between">
            <p className="text-[10px] font-semibold tracking-wider text-slate-400">
              SELECT INTELLIGENCE MODE
            </p>

            <span className="text-[9px] text-slate-600">
              {activeMode?.description}
            </span>
          </div>

          <div className="grid grid-cols-3 gap-2">
            {MODES.map(({ id, label, icon: Icon }) => {
              const selected = mode === id;

              return (
                <button
                  key={id}
                  type="button"
                  disabled={isThinking}
                  onClick={() => setMode(id)}
                  aria-pressed={selected}
                  className={`flex min-w-0 items-center justify-center gap-2 rounded-xl border px-2 py-3 text-[10px] font-medium transition sm:px-3 ${
                    selected
                      ? "border-cyan-400/30 bg-cyan-400/[0.09] text-cyan-300 shadow-[0_0_18px_rgba(0,217,255,0.05)]"
                      : "border-white/[0.07] bg-white/[0.02] text-slate-500 hover:border-white/20 hover:text-slate-300"
                  } disabled:cursor-not-allowed disabled:opacity-50`}
                >
                  <Icon size={14} className="shrink-0" />
                  <span className="truncate">{label}</span>
                  {selected && (
                    <CheckCircle2
                      size={11}
                      className="hidden shrink-0 sm:block"
                    />
                  )}
                </button>
              );
            })}
          </div>
        </div>

        {/* Input */}
        <form
          onSubmit={handleSubmit}
          className="mx-auto mt-4 flex max-w-3xl items-center gap-2 rounded-xl border border-white/[0.09] bg-[#080E18] p-2 transition focus-within:border-cyan-400/40 focus-within:shadow-[0_0_25px_rgba(0,217,255,0.04)]"
        >
          <div className="pl-2 text-cyan-400">
            <Radio size={17} />
          </div>

          <input
            ref={inputRef}
            value={command}
            onChange={(event) => setCommand(event.target.value)}
            disabled={isThinking}
            placeholder={`Ask Scout to ${mode}...`}
            aria-label="Enter a request for Scout"
            className="min-w-0 flex-1 bg-transparent px-2 py-3 text-sm text-white outline-none placeholder:text-slate-600 disabled:opacity-50"
          />

          <button
            type="button"
            disabled
            aria-label="Voice input not available yet"
            title="Voice recognition has not been implemented"
            className="cursor-not-allowed rounded-lg p-3 text-slate-600 opacity-50"
          >
            <Mic size={17} />
          </button>

          <button
            type="submit"
            disabled={!command.trim() || isThinking}
            aria-label="Submit request"
            className="rounded-lg bg-cyan-400 p-3 text-[#06101A] transition hover:bg-cyan-300 disabled:cursor-not-allowed disabled:opacity-30"
          >
            {isThinking ? (
              <LoaderCircle size={17} className="animate-spin" />
            ) : (
              <ArrowUp size={17} />
            )}
          </button>
        </form>

        <div className="mt-3 flex flex-wrap items-center justify-center gap-x-4 gap-y-2 text-[9px] tracking-wider text-slate-600">
          <span>ENTER TO SUBMIT</span>
          <span className="text-slate-700">•</span>
          <span>SCOUT IS READ-ONLY</span>
          <span className="text-slate-700">•</span>
          <span>VOICE COMING LATER</span>
        </div>
      </div>
    </section>
  );
}

export default AssistantPanel;
