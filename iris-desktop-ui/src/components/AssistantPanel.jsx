
import { useEffect, useRef, useState } from "react";
import {
  ArrowUp,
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
  FolderOpen,
  FileText,
  Image as ImageIcon,
  Paperclip,
  X,
  Volume2,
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
  launchApplication,
  closeApplication,
  speakWithIris,
  chatWithIris,
  startVoiceListening,
  createConversation,
  getConversation,
  sendConversationMessage,
  stopVoiceListening,
  getVoiceEvent,
  setSystemVolume,
  adjustSystemVolume,
  setSystemBrightness,
  adjustSystemBrightness,
  muteSystemVolume,
  unmuteSystemVolume,
  cloneRepository,
  captureScreenWithIris,
  analyzeScreenImage,

} from "../services/irisBridge";

/* -------------------------------------------------------
   CONFIGURATION
------------------------------------------------------- */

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
  {
    id: "conversation",
    label: "Conversation",
    description: "Natural conversation with IRIS",
    icon: Sparkles,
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

const INITIAL_MESSAGE = {
  id: "welcome",
  role: "assistant",
  agent: "scout",
  text:
    "Your IRIS intelligence system is ready. Scout is connected to the Python runtime. What would you like to investigate?",
  operation: null,
  timestamp: new Date().toISOString(),
};

/* -------------------------------------------------------
   LOCAL REQUEST CLASSIFICATION
------------------------------------------------------- */

function classifyLocalRequest(query) {
  const normalised = query
    .toLowerCase()
    .replace(/[?!.,]/g, "")
    .trim();

  const isAction =
    /\b(find|search|locate|show|list|display|open)\b/.test(normalised);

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

  if (/^(find|locate)\b/.test(normalised)) {
    return "local_files";
  }

  return null;
}

function getGitCloneTarget(query) {
  const cleaned = stripWakePhrase(query).trim();

  // Require an explicit clone/download instruction.
  if (!/\b(clone|download)\b/i.test(cleaned)) {
    return null;
  }

  const match = cleaned.match(
    /https:\/\/github\.com\/[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+(?:\.git)?/i
  );

  if (!match) return null;

  const repositoryUrl = match[0].replace(/[.,!?;:]+$/, "");

  return {
    repositoryUrl,
    destinationName: null,
  };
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
function getChromeCommandTarget(query) {
  const cleaned = stripWakePhrase(query);

  const searchMatch = cleaned.match(
    /^open\s+(?:google\s+)?chrome\s+and\s+search(?:\s+for)?\s+(.+)$/i
  );

  if (searchMatch) {
    return searchMatch[1].trim();
  }

  const openMatch = cleaned.match(
    /^open\s+(?:google\s+)?chrome(?:\s+(.*))?$/i
  );

  if (openMatch) {
    return (openMatch[1] || "").trim();
  }

  return null;
}

function getApplicationLaunchTarget(query) {
  const cleaned = stripWakePhrase(query)
    .replace(/[?!.,]/g, "")
    .trim();

  // Preserve existing Scout/Operator file and folder routing.
  if (classifyLocalRequest(cleaned)) return null;

  const match = cleaned.match(
    /^(?:please\s+)?(?:open|launch|start|run)\s+(?:the\s+)?(.+?)\s*$/i
  );

  if (!match) return null;

  let appName = match[1]
    .replace(/\s+(?:application|app|program)$/i, "")
    .trim();

  if (!appName) return null;

  // Normalize common names to the exact Windows catalogue names.
  const aliases = {
    "microsoft word": "Word",
    "ms word": "Word",
    "microsoft excel": "Excel",
    "ms excel": "Excel",
    "microsoft powerpoint": "PowerPoint",
    "ms powerpoint": "PowerPoint",
    "microsoft onenote": "OneNote",
    "microsoft edge": "Microsoft Edge",
  };

  return aliases[appName.toLowerCase()] || appName;
}


function getApplicationCloseTarget(query) {
  const cleaned = stripWakePhrase(query)
    .replace(/[?!.,]/g, "")
    .trim();

  // Never intercept Scout file and folder requests.
  if (classifyLocalRequest(cleaned)) return null;

  const match = cleaned.match(
    /^(?:please\s+)?(?:close|quit|exit)\s+(?:the\s+)?(.+?)\s*$/i
  );

  if (!match) return null;

  const appName = match[1]
    .replace(/\s+(?:application|app|program)$/i, "")
    .trim();

  if (!appName) return null;

  const aliases = {
    "microsoft excel": "Excel",
    "ms excel": "Excel",
    "microsoft settings": "Settings",
    "windows settings": "Settings",
  };

  return aliases[appName.toLowerCase()] || appName;
}



function getSystemControlCommand(query) {
  const numberWords = {
    zero: 0,
    one: 1,
    two: 2,
    three: 3,
    four: 4,
    five: 5,
    six: 6,
    seven: 7,
    eight: 8,
    nine: 9,
    ten: 10,
    eleven: 11,
    twelve: 12,
    thirteen: 13,
    fourteen: 14,
    fifteen: 15,
    sixteen: 16,
    seventeen: 17,
    eighteen: 18,
    nineteen: 19,
    twenty: 20,
    thirty: 30,
    forty: 40,
    fifty: 50,
    sixty: 60,
    seventy: 70,
    eighty: 80,
    ninety: 90,
  };

  let cleaned = stripWakePhrase(query)
    .toLowerCase()
    .replace(/[?!.,]/g, "")
    .trim()
    .replace(/\s+/g, " ");

  // Convert spoken compound numbers, e.g. "twenty five" to "25".
  cleaned = cleaned
    .replace(/\b(one hundred|a hundred)\b/g, "100")
    .replace(
      /\b(twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)\s+(one|two|three|four|five|six|seven|eight|nine)\b/g,
      (_, tens, units) =>
        String(numberWords[tens] + numberWords[units]),
    )
    .replace(
      /\b(zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)\b/g,
      (word) => String(numberWords[word]),
    );

  // Correct one narrowly identified speech-recognition error:
  // "it is brightness to zero" -> "set brightness to 0".
  cleaned = cleaned.replace(
    /^(?:it is|it's) (screen brightness|display brightness|brightness|volume|sound) to\b/,
    "set $1 to",
  );

  if (!cleaned) return null;

  // Mute and unmute commands.
  if (/^(please )?(mute|silence)( (the|my))?( volume| sound)?$/.test(cleaned)) {
    return {
      device: "volume",
      mode: "mute",
    };
  }

  if (/^(please )?(unmute|unsilence)( (the|my))?( volume| sound)?$/.test(cleaned)) {
    return {
      device: "volume",
      mode: "unmute",
    };
  }

  const devicePattern =
    "(screen brightness|display brightness|brightness|volume|sound)";

  // Absolute level: "reduce volume to 10%" or "set brightness to 60%".
  const absoluteMatch = cleaned.match(
    new RegExp(
      `^(?:please )?(?:(?:set|change|adjust|increase|reduce|lower|raise) )?(?:(?:the|my) )?${devicePattern}(?: level)? to (\\d{1,3})(?: percent|%)?$`
    )
  );

  if (absoluteMatch) {
    const device = absoluteMatch[1].includes("brightness")
      ? "brightness"
      : "volume";

    const value = Number(absoluteMatch[2]);

    if (value > 100) {
      return {
        error: "The level must be between 0 and 100 percent.",
      };
    }

    return {
      device,
      mode: "set",
      value,
    };
  }

  // Relative level: "increase volume by 20%".
  const relativeMatch = cleaned.match(
    /^(?:please )?(increase|raise|boost|decrease|reduce|lower) (?:(?:the|my) )?(screen brightness|display brightness|brightness|volume|sound)(?: by (\d{1,3})(?: percent|%)?)?$/
  );

  if (relativeMatch) {
    const action = relativeMatch[1];
    const deviceName = relativeMatch[2];
    const amount = relativeMatch[3]
      ? Number(relativeMatch[3])
      : 5;

    if (amount < 1 || amount > 100) {
      return {
        error: "The adjustment must be between 1 and 100 percentage points.",
      };
    }

    return {
      device: deviceName.includes("brightness")
        ? "brightness"
        : "volume",
      mode: "adjust",
      value: ["increase", "raise", "boost"].includes(action)
        ? amount
        : -amount,
    };
  }
  // "Turn up volume by 20%" or "turn down brightness".
  const turnMatch = cleaned.match(
    /^(?:please )?turn (up|down) (?:(?:the|my) )?(screen brightness|display brightness|brightness|volume|sound)(?: by (\d{1,3})(?: percent|%)?)?$/
  );

  if (turnMatch) {
    const amount = turnMatch[3]
      ? Number(turnMatch[3])
      : 5;

    if (amount < 1 || amount > 100) {
      return {
        error: "The adjustment must be between 1 and 100 percentage points.",
      };
    }

    return {
      device: turnMatch[2].includes("brightness")
        ? "brightness"
        : "volume",
      mode: "adjust",
      value: turnMatch[1] === "up" ? amount : -amount,
    };
  }

  return null;
}
/* -------------------------------------------------------
   REPORT FORMATTING
------------------------------------------------------- */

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

  return /^[A-Z][A-Z0-9\s&—:()/-]+$/.test(value) &&
    /[A-Z]/.test(value);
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

  const labelMatch = trimmed.match(
    /^([A-Za-z][A-Za-z0-9 _/-]{1,35}):\s*(.*)$/,
  );

  if (labelMatch && !/^https?:\/\//i.test(labelMatch[1])) {
    return (
      <p className="break-words text-[12px] leading-6 text-slate-300">
        <span className="font-medium text-slate-400">
          {labelMatch[1]}:
        </span>{" "}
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

        const isSourceList =
          /SOURCE LIST|RANKED SOURCES|SEARCH SOURCES/i.test(
            section.heading,
          );

        const content = (
          <div className="space-y-1">
            {section.lines.map((line, lineIndex) => (
              <ReportLine
                key={`${index}-${lineIndex}`}
                line={line}
              />
            ))}
          </div>
        );

        if (isExtractedEvidence || isSourceList) {
          return (
            <details
              key={index}
              className="group overflow-hidden rounded-xl border border-white/[0.07] bg-[#080F1A]/80"
            >
              <summary className="flex cursor-pointer list-none items-center justify-between gap-3 px-4 py-3 transition hover:bg-white/[0.025]">
                <span className="flex min-w-0 items-center gap-2 text-[10px] font-semibold tracking-[0.13em] text-cyan-300">
                  {isExtractedEvidence ? (
                    <BookOpen size={13} />
                  ) : (
                    <Search size={13} />
                  )}

                  <span className="truncate">
                    {section.heading}
                  </span>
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

/* -------------------------------------------------------
   MESSAGE CARD
------------------------------------------------------- */

function MessageCard({
  message,
  onRetry,
  retrying,
  onOpen,
  openingPath,
  onSpeak,
  speakingMessageId,
  speechError,
}) {
  const isUser = message.role === "user";
  const isError = message.isError;

  return (
    <article
      className={`group relative min-w-0 rounded-2xl border p-4 sm:p-5 ${isUser
        ? "ml-3 border-cyan-400/15 bg-cyan-400/[0.055] sm:ml-10"
        : isError
          ? "mr-3 border-amber-400/20 bg-amber-400/[0.045] sm:mr-8"
          : "mr-3 border-white/[0.07] bg-[#101A29]/75 sm:mr-8"
        }`}
    >
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <div
            className={`flex h-7 w-7 items-center justify-center rounded-lg ${isUser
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
              className={`text-[10px] font-bold tracking-[0.16em] ${isUser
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
                    : message.agent === "scout"
                      ? "IRIS · SCOUT"
                      : "IRIS · ASSISTANT"}
            </p>

            <p className="mt-0.5 text-[9px] text-slate-600">
              {isUser
                ? "Your request"
                : isError
                  ? "Request failed"
                  : message.agent === "operator"
                    ? "Controlled desktop action"
                    : message.agent === "scout"
                      ? "Read-only research and evidence"
                      : "Natural conversation"}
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

          <div className="mt-4 flex items-center gap-2">
            <button
              type="button"
              onClick={() => onSpeak(message)}
              disabled={
                Boolean(speakingMessageId) &&
                speakingMessageId !== message.id
              }
              className="inline-flex items-center gap-2 rounded-lg border border-cyan-400/20 bg-cyan-400/[0.07] px-3 py-2 text-[10px] font-semibold text-cyan-300 transition hover:bg-cyan-400/[0.13] disabled:cursor-not-allowed disabled:opacity-40"
            >
              <Volume2 size={13} />

              {speakingMessageId === message.id
                ? "GENERATING / PLAYING..."
                : "LISTEN TO RESPONSE"}
            </button>
          </div>

          {speechError && (
            <p
              role="alert"
              className="mt-2 text-[10px] leading-5 text-amber-300"
            >
              {speechError}
            </p>
          )}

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
                const Icon =
                  match.kind === "folder" ? FolderOpen : FileText;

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
                        <LoaderCircle
                          size={12}
                          className="animate-spin"
                        />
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

function stripWakePhrase(query) {
  return String(query || "")
    .trim()
    .replace(/^(hey|hello)\s+iris[\s,.:;-]*/i, "")
    .trim();
}


/* -------------------------------------------------------
   MAIN ASSISTANT PANEL
------------------------------------------------------- */

function AssistantPanel({ onActivity, conversationId,
  onConversationChange, }) {
  const [command, setCommand] = useState("");
  const [mode, setMode] = useState("conversation");

  // SCREEN INTELLIGENCE: manual screenshot attachment
  const [selectedImage, setSelectedImage] = useState(null);
  const [imagePreview, setImagePreview] = useState(null);
  const [cloudConsent, setCloudConsent] = useState(false);
  const [imageAnalysisLoading, setImageAnalysisLoading] = useState(false);
  const [imageError, setImageError] = useState(null);

  const imageInputRef = useRef(null);
  const imagePreviewUrlRef = useRef(null);
  const screenAnalysisVoiceRef = useRef(false);

  // Task state and voice playback state are separate.
  const [status, setStatus] = useState("idle");

  const [messages, setMessages] = useState([INITIAL_MESSAGE]);
  const [activeRequest, setActiveRequest] = useState(null);

  const [openingPath, setOpeningPath] = useState(null);

  const [speakingMessageId, setSpeakingMessageId] = useState(null);
  const [speechError, setSpeechError] = useState(null);
  const [speechErrorMessageId, setSpeechErrorMessageId] =
    useState(null);

  const audioRef = useRef(null);
  const audioUrlRef = useRef(null);
  const speechRequestIdRef = useRef(0);

  const conversationRef = useRef(null);
  const inputRef = useRef(null);
  const skipNextConversationLoadRef = useRef(false);
  // Voice event processing references.
  const processCommandRef = useRef(null);
  const statusRef = useRef(status);



  const handleImageSelect = (event) => {
    const file = event.target.files?.[0];

    // Allow selecting the same file again later.
    event.target.value = "";

    if (!file) return;

    const allowedTypes = ["image/png", "image/jpeg"];

    if (!allowedTypes.includes(file.type)) {
      setImageError("Unsupported image. Please select a PNG or JPEG file.");
      return;
    }

    if (file.size > 10 * 1024 * 1024) {
      setImageError("Image exceeds the 10 MB limit.");
      return;
    }

    // Release the previous preview URL.
    if (imagePreviewUrlRef.current) {
      URL.revokeObjectURL(imagePreviewUrlRef.current);
    }

    const previewUrl = URL.createObjectURL(file);

    imagePreviewUrlRef.current = previewUrl;

    setSelectedImage(file);
    setImagePreview(previewUrl);
    setCloudConsent(false);
    setImageError(null);
  };

  const handleRemoveImage = () => {
    if (imagePreviewUrlRef.current) {
      URL.revokeObjectURL(imagePreviewUrlRef.current);
      imagePreviewUrlRef.current = null;
    }

    setSelectedImage(null);
    setImagePreview(null);
    setCloudConsent(false);
    setImageError(null);

    if (imageInputRef.current) {
      imageInputRef.current.value = "";
    }
  };


  // Load the selected conversation from persistent SQLite storage.
  useEffect(() => {
    let cancelled = false;

    const loadSelectedConversation = async () => {
      if (!conversationId) {
        setMessages([INITIAL_MESSAGE]);
        return;
      }

      if (skipNextConversationLoadRef.current) {
        skipNextConversationLoadRef.current = false;
        return;
      }

      setMessages([]);

      try {
        const result = await getConversation(conversationId);

        if (cancelled) return;

        if (!result?.ok || !result.conversation) {
          throw new Error("Could not load this conversation.");
        }

        const savedMessages = result.conversation.messages || [];

        const restoredMessages = savedMessages.map((item) => ({
          id: String(item.id),
          role: item.role,
          agent: item.role === "assistant" ? "iris" : undefined,
          text: item.content,
          operation: "conversation",
          timestamp: item.created_at,
        }));

        setMessages(
          restoredMessages.length > 0
            ? restoredMessages
            : [INITIAL_MESSAGE],
        );
      } catch (error) {
        if (!cancelled) {
          setMessages([
            {
              id: `load-error-${Date.now()}`,
              role: "assistant",
              agent: "iris",
              text:
                error?.message ||
                "IRIS could not restore this conversation.",
              isError: true,
              timestamp: new Date().toISOString(),
            },
          ]);
        }
      }
    };

    loadSelectedConversation();

    return () => {
      cancelled = true;
    };
  }, [conversationId]);

  useEffect(() => {
    return () => {
      if (imagePreviewUrlRef.current) {
        URL.revokeObjectURL(imagePreviewUrlRef.current);
        imagePreviewUrlRef.current = null;
      }
    };
  }, []);



  statusRef.current = status;

  const isThinking = status === "thinking";
  const isSpeaking = Boolean(speakingMessageId);

  const neuralStatus = isThinking
    ? "thinking"
    : isSpeaking
      ? "speaking"
      : "idle";

  const statusLabels = {
    idle: "SCOUT READY",
    thinking: "SCOUT PROCESSING",
    speaking: "IRIS SPEAKING",
  };

  const activeMode = MODES.find((item) => item.id === mode);

  /* -----------------------------------------------------
     FISH AUDIO PLAYBACK
  ----------------------------------------------------- */

  const handleSpeak = async (message) => {
    // Clicking the active response again stops playback.
    if (speakingMessageId === message.id) {
      speechRequestIdRef.current += 1;

      if (audioRef.current) {
        audioRef.current.pause();
        audioRef.current.currentTime = 0;
        audioRef.current.onended = null;
        audioRef.current.onerror = null;
        audioRef.current = null;
      }

      if (audioUrlRef.current) {
        URL.revokeObjectURL(audioUrlRef.current);
        audioUrlRef.current = null;
      }

      setSpeakingMessageId(null);
      setSpeechError(null);
      setSpeechErrorMessageId(null);

      return;
    }

    // Invalidate an earlier request before starting another.
    const requestId = ++speechRequestIdRef.current;

    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.onended = null;
      audioRef.current.onerror = null;
      audioRef.current = null;
    }

    if (audioUrlRef.current) {
      URL.revokeObjectURL(audioUrlRef.current);
      audioUrlRef.current = null;
    }

    setSpeakingMessageId(message.id);
    setSpeechError(null);
    setSpeechErrorMessageId(null);

    try {
      const text = String(message.text || "").trim();

      if (!text) {
        throw new Error("There is no text to speak.");
      }

      if (text.length > 1000) {
        throw new Error(
          "This response exceeds the current 1,000-character speech limit.",
        );
      }

      const audioBlob = await speakWithIris(text);

      // Ignore outdated responses.
      if (requestId !== speechRequestIdRef.current) {
        return;
      }

      if (!(audioBlob instanceof Blob) || audioBlob.size === 0) {
        throw new Error("Fish Audio returned an empty audio response.");
      }

      const audioUrl = URL.createObjectURL(audioBlob);
      audioUrlRef.current = audioUrl;

      const audio = new Audio(audioUrl);
      audioRef.current = audio;

      const cleanup = () => {
        if (audioRef.current === audio) {
          audioRef.current = null;
          setSpeakingMessageId(null);
        }

        if (audioUrlRef.current === audioUrl) {
          URL.revokeObjectURL(audioUrl);
          audioUrlRef.current = null;
        }
      };

      audio.onended = cleanup;

      audio.onerror = () => {
        if (requestId === speechRequestIdRef.current) {
          setSpeechError(
            "The generated audio could not be played.",
          );
          setSpeechErrorMessageId(message.id);
        }

        cleanup();
      };

      await audio.play();
    } catch (error) {
      if (requestId !== speechRequestIdRef.current) {
        return;
      }

      console.error("IRIS speech playback failed:", error);

      if (audioRef.current) {
        audioRef.current.pause();
        audioRef.current.onended = null;
        audioRef.current.onerror = null;
        audioRef.current = null;
      }

      if (audioUrlRef.current) {
        URL.revokeObjectURL(audioUrlRef.current);
        audioUrlRef.current = null;
      }

      setSpeakingMessageId(null);

      setSpeechError(
        error?.message ||
        "IRIS could not generate or play this response.",
      );

      setSpeechErrorMessageId(message.id);
    }
  };

  /* -----------------------------------------------------
     CONVERSATION SCROLLING
  ----------------------------------------------------- */

  useEffect(() => {
    const container = conversationRef.current;

    if (!container) return;

    container.scrollTo({
      top: container.scrollHeight,
      behavior: "smooth",
    });
  }, [messages, status, speakingMessageId]);

  /* -----------------------------------------------------
     AUDIO RESOURCE CLEANUP
  ----------------------------------------------------- */

  useEffect(() => {
    return () => {
      speechRequestIdRef.current += 1;

      if (audioRef.current) {
        audioRef.current.pause();
        audioRef.current.onended = null;
        audioRef.current.onerror = null;
        audioRef.current = null;
      }

      if (audioUrlRef.current) {
        URL.revokeObjectURL(audioUrlRef.current);
        audioUrlRef.current = null;
      }
    };
  }, []);

  /* -----------------------------------------------------
     SCOUT REQUEST EXECUTION
  ----------------------------------------------------- */

  const executeRequest = async ({
    query,
    operation,
    retryMessageId = null,
  }) => {
    const requestScout = REQUEST_HANDLERS[operation];

    if (!requestScout) {
      console.error("Unknown Scout operation:", operation);
      return;
    }

    setStatus("thinking");

    setActiveRequest({
      query,
      operation,
      retryMessageId,
    });

    if (retryMessageId) {
      setMessages((previous) =>
        previous.filter(
          (message) => message.id !== retryMessageId,
        ),
      );
    }

    try {
      const requestQuery =
        operation === "local_files" ||
          operation === "local_folder_search"
          ? extractLocalSearchTerm(query)
          : query;

      if (
        (operation === "local_files" ||
          operation === "local_folder_search") &&
        !requestQuery
      ) {
        throw new Error(
          "Please specify a file or folder name to search for.",
        );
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
          agent: "scout",
          text: response.result,
          matches: response.matches || [],
          operation: response.operation || operation,
          timestamp:
            response.timestamp || new Date().toISOString(),
        },
      ]);

      onActivity?.(
        `Scout ${operation}`,
        `Completed ${operation} request: ${query}`,
      );
    } catch (error) {
      const errorMessage =
        error?.message ||
        "Something went wrong while contacting Scout.";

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

  /* -----------------------------------------------------
     OPERATOR: OPEN LOCAL FILE OR FOLDER
  ----------------------------------------------------- */

  const handleOpenPath = async (messageId, match) => {
    if (openingPath) return;

    setOpeningPath(match.path);

    try {
      const response = await openLocalPath(
        match.path,
        match.kind,
      );

      if (!response?.ok) {
        throw new Error(
          response?.detail ||
          "Operator could not open this item.",
        );
      }

      setMessages((previous) =>
        previous.map((message) =>
          message.id === messageId
            ? {
              ...message,
              actionStatus: response.result,
            }
            : message,
        ),
      );

      onActivity?.("Operator opened item", response.result);
    } catch (error) {
      const errorMessage =
        error?.message || "Could not open this item.";

      setMessages((previous) =>
        previous.map((message) =>
          message.id === messageId
            ? {
              ...message,
              actionStatus: `Opening failed: ${errorMessage}`,
            }
            : message,
        ),
      );

      onActivity?.("Operator action failed", errorMessage);
    } finally {
      setOpeningPath(null);
    }
  };

  /* -----------------------------------------------------
     SHARED COMMAND PROCESSOR
  ----------------------------------------------------- */
  const processCommand = async (
    rawQuery,
    { source = "text" } = {},
  ) => {
    const query = stripWakePhrase(rawQuery);
    const screenshotRequest =
      /\b(screenshot|screen\s*shot|capture\s+(my\s+)?screen|look\s+at\s+(my\s+)?screen|what'?s\s+on\s+my\s+screen|analy[sz]e\s+(my\s+)?screen)\b/i.test(query);

    if (!query || statusRef.current === "thinking") return;


    // OPERATOR: Git clone requests must be classified before
    // Scout folder searches and ordinary application launches.
    const gitCloneTarget = getGitCloneTarget(query);

    const systemControlTarget =
      gitCloneTarget === null
        ? getSystemControlCommand(query)
        : null;

    const closeApplicationTarget =
      gitCloneTarget === null &&
        systemControlTarget === null
        ? getApplicationCloseTarget(query)
        : null;

    const chromeTarget =
      gitCloneTarget === null &&
        closeApplicationTarget === null &&
        systemControlTarget === null
        ? getChromeCommandTarget(rawQuery)
        : null;

    const applicationTarget =
      gitCloneTarget === null &&
        chromeTarget === null &&
        closeApplicationTarget === null &&
        systemControlTarget === null
        ? getApplicationLaunchTarget(query)
        : null;

    const localOperation =
      gitCloneTarget === null &&
        chromeTarget === null &&
        applicationTarget === null &&
        closeApplicationTarget === null &&
        systemControlTarget === null
        ? classifyLocalRequest(query)
        : null;


    const operation =
      screenshotRequest
        ? "screen_capture"
        : gitCloneTarget !== null
          ? "clone_repository"
          : systemControlTarget !== null
            ? "system_control"
            : closeApplicationTarget !== null
              ? "close_application"
              : chromeTarget !== null
                ? "launch_chrome"
                : applicationTarget !== null
                  ? "launch_application"
                  : localOperation || mode;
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

    setStatus("thinking");

    setActiveRequest({
      query,
      operation,
      retryMessageId: null,
    });

    try {
      // SCREEN INTELLIGENCE: voice-triggered local screen capture.
      if (screenshotRequest) {
        const screenshot = await captureScreenWithIris();

        if (imagePreviewUrlRef.current) {
          URL.revokeObjectURL(imagePreviewUrlRef.current);
        }

        const previewUrl = URL.createObjectURL(screenshot);

        imagePreviewUrlRef.current = previewUrl;
        screenAnalysisVoiceRef.current = source === "voice";
        setSelectedImage(screenshot);
        setImagePreview(previewUrl);
        setCloudConsent(false);
        setImageError(null);
        setCommand(query);

        const message = {
          id: `screen-capture-${Date.now()}`,
          role: "assistant",
          agent: "iris",
          text:
            "I've captured your screen locally. Your question is ready. " +
            "Review the screenshot, approve cloud analysis using the checkbox, " +
            "then submit your question. Nothing has been uploaded yet.",
          operation: "screen_capture",
          timestamp: new Date().toISOString(),
        };

        setMessages((previous) => [...previous, message]);

        onActivity?.(
          "Screen captured",
          "Waiting for your cloud-analysis approval.",
        );

        if (source === "voice") {
          await handleSpeak(message);
        }

        return;
      }
      // OPERATOR: Clone and verify a GitHub repository,
      // then open the project in Visual Studio Code.
      if (gitCloneTarget !== null) {
        let gitBashOpened = false;

        // Git Bash is opened for the user's convenience.
        // The actual clone uses the verified git.exe backend.
        try {
          const terminalResult = await launchApplication("Git Bash");
          gitBashOpened = terminalResult?.ok === true;
        } catch (terminalError) {
          console.warn(
            "Git Bash could not be opened:",
            terminalError,
          );
        }

        const result = await cloneRepository(
          gitCloneTarget.repositoryUrl,
          gitCloneTarget.destinationName,
        );

        if (!result?.ok || !result.verified) {
          throw new Error(
            result?.detail ||
            "IRIS could not verify the cloned repository.",
          );
        }

        const messageText = [
          "Repository cloned and verified.",
          `Repository: ${result.repository}`,
          `Project folder: ${result.path}`,
          result.vscode_opened
            ? "Visual Studio Code opened the project."
            : "The repository was cloned, but Visual Studio Code could not be opened.",
          gitBashOpened
            ? "Git Bash was also opened."
            : "Git Bash could not be opened; the clone was performed directly through Git.",
        ].join("\n");

        const message = {
          id: `operator-${Date.now()}`,
          role: "assistant",
          agent: "operator",
          text: messageText,
          operation: "clone_repository",
          timestamp: result.timestamp || new Date().toISOString(),
        };

        setMessages((previous) => [...previous, message]);

        onActivity?.(
          "Repository cloned",
          `${result.repository} → ${result.path}`,
        );

        if (source === "voice") {
          await handleSpeak(message);
        }

        return;
      }
      // OPERATOR: Local Windows volume and brightness controls.
      if (systemControlTarget !== null) {
        if (systemControlTarget.error) {
          throw new Error(systemControlTarget.error);
        }

        const { device, mode: controlMode, value } =
          systemControlTarget;

        let result;

        if (device === "volume") {
          if (controlMode === "mute") {
            result = await muteSystemVolume();
          } else if (controlMode === "unmute") {
            result = await unmuteSystemVolume();
          } else {
            result =
              controlMode === "set"
                ? await setSystemVolume(value)
                : await adjustSystemVolume(value);
          }
        } else {
          result =
            controlMode === "set"
              ? await setSystemBrightness(value)
              : await adjustSystemBrightness(value);
        }

        if (!result?.ok || typeof result.level !== "number") {
          throw new Error(
            result?.detail ||
            `IRIS could not change the system ${device}.`,
          );
        }

        const label =
          device === "volume" ? "Volume" : "Brightness";

        const message = {
          id: `operator-${Date.now()}`,
          role: "assistant",
          agent: "operator",
          text:
            device === "volume" && controlMode === "mute"
              ? "System volume muted."
              : device === "volume" && controlMode === "unmute"
                ? `System volume unmuted at ${result.level}%.`
                : `${label} is now ${result.level}%.`,
          operation: "system_control",
          timestamp: new Date().toISOString(),
        };

        setMessages((previous) => [...previous, message]);

        onActivity?.(
          `${label} adjusted`,
          `Windows ${device} is now ${result.level}%.`,
        );

        if (source === "voice") {
          await handleSpeak(message);
        }

        return;
      }
      // OPERATOR: Computer actions.
      if (chromeTarget !== null) {
        const result = await openChrome(chromeTarget);

        if (!result?.ok) {
          throw new Error(
            result?.detail || "Chrome command failed.",
          );
        }

        const message = {
          id: `operator-${Date.now()}`,
          role: "assistant",
          agent: "operator",
          text: `Hey Admin, opening Chrome${chromeTarget
            ? ` and searching for ${chromeTarget}`
            : ""
            }.`,
          operation: "launch_chrome",
          timestamp: new Date().toISOString(),
        };

        setMessages((previous) => [...previous, message]);

        onActivity?.("Operator command", result.result);

        if (source === "voice") {
          await handleSpeak(message);
        }

        return;
      }

      // OPERATOR: Gracefully close a verified running application.
      if (closeApplicationTarget !== null) {
        const result = await closeApplication(closeApplicationTarget);

        if (!result?.ok) {
          throw new Error(
            result?.detail ||
            `IRIS could not close ${closeApplicationTarget}.`
          );
        }

        const message = {
          id: `operator-${Date.now()}`,
          role: "assistant",
          agent: "operator",
          text: result.message ||
            `IRIS requested closure of ${result.application || closeApplicationTarget}.`,
          operation: "close_application",
          timestamp: result.timestamp || new Date().toISOString(),
        };

        setMessages((previous) => [...previous, message]);

        onActivity?.(
          "Application close requested",
          result.application || closeApplicationTarget
        );

        if (source === "voice") {
          await handleSpeak(message);
        }

        return;
      }

      // OPERATOR: Launch a verified installed application.
      if (applicationTarget !== null) {
        const result = await launchApplication(applicationTarget);

        if (!result?.ok) {
          throw new Error(
            result?.detail ||
            `IRIS could not launch ${applicationTarget}.`
          );
        }

        const message = {
          id: `operator-${Date.now()}`,
          role: "assistant",
          agent: "operator",
          text: `Hey Admin, opening ${result.application || applicationTarget}.`,
          operation: "launch_application",
          timestamp: result.timestamp || new Date().toISOString(),
        };

        setMessages((previous) => [...previous, message]);

        onActivity?.(
          "Application launched",
          result.application || applicationTarget
        );

        if (source === "voice") {
          await handleSpeak(message);
        }

        return;
      }

      // SCOUT: Local file operations.
      if (localOperation) {
        await executeRequest({
          query,
          operation: localOperation,
        });
        return;
      }

      // SCOUT: Explicit research modes.
      if (mode !== "conversation") {
        await executeRequest({
          query,
          operation: mode,
        });
        return;
      }

      // IRIS: Natural conversation.

      // IRIS: Persistent natural conversation.
      let targetConversationId = conversationId;

      // Create a persistent conversation when the user
      // starts chatting without an existing conversation.
      if (!targetConversationId) {
        const created = await createConversation();

        if (!created?.ok || !created.conversation?.id) {
          throw new Error(
            "IRIS could not create a persistent conversation.",
          );
        }

        targetConversationId = created.conversation.id;

        // Keep the current optimistic message visible.
        skipNextConversationLoadRef.current = true;
        onConversationChange?.(targetConversationId);
      }

      const result = await sendConversationMessage(
        targetConversationId,
        query,
      );

      if (!result?.ok || !result.response) {
        throw new Error(
          result?.detail || "IRIS could not generate a response.",
        );
      }

      const message = {
        id: `iris-${Date.now()}`,
        role: "assistant",
        agent: "iris",
        text: result.response,
        operation: "conversation",
        timestamp: new Date().toISOString(),
      };

      setMessages((previous) => [...previous, message]);

      onActivity?.("IRIS conversation", query);

      if (source === "voice") {
        await handleSpeak(message);
      }

    } catch (error) {
      const errorMessage = error?.message || "IRIS request failed.";

      setMessages((previous) => [
        ...previous,
        {
          id: `iris-error-${Date.now()}`,
          role: "assistant",
          agent: "iris",
          text: errorMessage,
          operation,
          isError: true,
          timestamp: new Date().toISOString(),
        },
      ]);

      onActivity?.("IRIS error", errorMessage);
    } finally {
      setStatus("idle");
      setActiveRequest(null);
    }
  };
  // Always expose the latest command processor to voice polling.
  processCommandRef.current = processCommand;

  /* -----------------------------------------------------
     AUTOMATIC IRIS VOICE LISTENING
  ----------------------------------------------------- */

  useEffect(() => {
    let cancelled = false;

    const delay = (milliseconds) =>
      new Promise((resolve) => {
        window.setTimeout(resolve, milliseconds);
      });

    const pollVoiceEvents = async () => {
      while (!cancelled) {
        try {
          const response = await getVoiceEvent();
          const event = response?.event;

          if (event?.type === "wake_detected") {
            console.info(
              "IRIS wake phrase detected:",
              event.phrase,
            );
          }

          if (
            event?.type === "command" &&
            typeof event.transcript === "string" &&
            event.transcript.trim()
          ) {
            console.info(
              "IRIS voice command:",
              event.transcript,
            );

            // Hold the recognized command while Scout or
            // Operator is processing another request.
            while (
              !cancelled &&
              statusRef.current === "thinking"
            ) {
              await delay(250);
            }

            if (
              !cancelled &&
              processCommandRef.current
            ) {
              await processCommandRef.current(
                event.transcript,
                { source: "voice" },
              );
            }
          }
        } catch (error) {
          if (!cancelled) {
            console.error(
              "IRIS voice event polling failed:",
              error,
            );

            await delay(1200);
          }
        }

        if (!cancelled) {
          await delay(350);
        }
      }
    };

    const startVoiceSystem = async () => {
      try {
        const response = await startVoiceListening();

        if (cancelled) return;

        if (!response?.ok) {
          throw new Error(
            response?.detail ||
            "IRIS could not start microphone listening.",
          );
        }

        console.info("IRIS voice listening started.");

        await pollVoiceEvents();
      } catch (error) {
        if (!cancelled) {
          console.error(
            "IRIS voice startup failed:",
            error,
          );
        }
      }
    };

    startVoiceSystem();

    return () => {
      cancelled = true;

      stopVoiceListening().catch((error) => {
        console.error(
          "IRIS microphone shutdown failed:",
          error,
        );
      });
    };
  }, []);



  const handleImageAnalysis = async (instruction) => {
    if (!selectedImage || !cloudConsent || imageAnalysisLoading) {
      return;
    }

    setImageAnalysisLoading(true);
    setImageError(null);
    setStatus("thinking");

    try {
      let targetConversationId = conversationId;

      if (!targetConversationId) {
        const created = await createConversation();

        if (!created?.ok || !created.conversation?.id) {
          throw new Error(
            "IRIS could not create a conversation for this screenshot."
          );
        }

        targetConversationId = created.conversation.id;

        skipNextConversationLoadRef.current = true;
        onConversationChange?.(targetConversationId);
      }

      const result = await analyzeScreenImage({
        image: selectedImage,
        instruction,
        cloudConsent,
        conversationId: targetConversationId,
      });

      if (
        !result?.ok ||
        !result.messages?.user_message ||
        !result.messages?.assistant_message
      ) {
        throw new Error(
          "Image analysis returned an incomplete conversation result."
        );
      }

      const userMessage = result.messages.user_message;
      const assistantMessage = result.messages.assistant_message;

      setMessages((previous) => [
        ...previous,
        {
          id: String(userMessage.id),
          role: "user",
          text: userMessage.content,
          operation: "screen_analysis",
          timestamp: userMessage.created_at,
        },
        {
          id: String(assistantMessage.id),
          role: "assistant",
          agent: "iris",
          text: assistantMessage.content,
          operation: "screen_analysis",
          model: result.model,
          image: result.image,
          timestamp: assistantMessage.created_at,
        },
      ]);

      onActivity?.(
        "Screenshot analyzed",
        `${result.image.width} × ${result.image.height} image`
      );

      handleRemoveImage();
      setCommand("");

      const shouldSpeak = screenAnalysisVoiceRef.current;
      screenAnalysisVoiceRef.current = false;

      if (shouldSpeak) {
        await handleSpeak({
          id: String(assistantMessage.id),
          text: assistantMessage.content,
        });
      }
    } catch (error) {
      setImageError(
        error.message || "IRIS could not analyze this screenshot."
      );
    } finally {
      setImageAnalysisLoading(false);
      setStatus("idle");
    }
  };


  /* -----------------------------------------------------
     TEXT INPUT SUBMISSION
  ----------------------------------------------------- */


  const handleSubmit = async (event) => {
    event.preventDefault();

    const query = command.trim();

    if (isThinking || imageAnalysisLoading) return;

    if (selectedImage) {
      if (!cloudConsent) {
        setImageError(
          "Please approve cloud analysis before sending this screenshot."
        );
        return;
      }

      await handleImageAnalysis(
        query ||
        "Analyze this screenshot and help me understand and solve the problem."
      );

      return;
    }

    if (!query) return;

    setCommand("");
    await processCommand(query);
  };


  /* -----------------------------------------------------
     RETRY FAILED REQUEST
  ----------------------------------------------------- */

  const handleRetry = async (message) => {
    if (
      isThinking ||
      !message.query ||
      !message.operation
    ) {
      return;
    }

    await executeRequest({
      query: message.query,
      operation: message.operation,
      retryMessageId: message.id,
    });
  };

  /* -----------------------------------------------------
     RENDER
  ----------------------------------------------------- */

  return (
    <section className="relative isolate overflow-hidden rounded-2xl border border-cyan-400/[0.12] bg-[#0C1421] shadow-[0_20px_80px_rgba(0,0,0,0.22)]">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_50%_25%,rgba(0,217,255,0.07),transparent_65%)]" />

      <div className="relative px-4 pb-6 pt-5 sm:px-6 sm:pb-7 sm:pt-7">

        {/* HEADER */}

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
            <Sparkles
              size={13}
              className="text-cyan-300"
            />

            <span className="text-[9px] font-semibold tracking-wider text-cyan-300">
              SCOUT AGENT
            </span>
          </div>
        </div>

        {/* NEURAL SPHERE */}

        <div className="relative mt-2">
          <NeuralSphere status={neuralStatus} />
        </div>

        {/* RUNTIME STATUS */}

        <div className="text-center">
          <div className="flex items-center justify-center gap-2">
            <span
              className={`h-1.5 w-1.5 rounded-full ${isThinking
                ? "animate-pulse bg-blue-400"
                : isSpeaking
                  ? "animate-pulse bg-cyan-300"
                  : "bg-cyan-400"
                }`}
            />

            <h3 className="font-display text-sm font-semibold tracking-[0.22em] text-cyan-200">
              {statusLabels[neuralStatus]}
            </h3>
          </div>

          <p className="mt-2 text-[9px] tracking-[0.12em] text-slate-500">
            READ-ONLY INTELLIGENCE · EVIDENCE GATHERING
          </p>
        </div>

        {/* CONVERSATION HEADING */}

        <div className="mb-3 mt-7 flex items-center justify-between gap-3">
          <div>
            <h3 className="text-xs font-semibold text-slate-200">
              Conversation
            </h3>

            <p className="mt-1 text-[9px] text-slate-600">
              Your messages and IRIS responses
            </p>
          </div>

          {mode === "conversation" ? (
            <div className="flex items-center gap-1.5 rounded-full border border-cyan-400/10 bg-cyan-400/[0.04] px-2.5 py-1.5">
              <Sparkles size={11} className="text-cyan-400" />

              <span className="text-[9px] text-cyan-300">
                IRIS ASSISTANT
              </span>
            </div>
          ) : (
            <div className="flex items-center gap-1.5 rounded-full border border-emerald-400/10 bg-emerald-400/[0.04] px-2.5 py-1.5">
              <ShieldCheck
                size={11}
                className="text-emerald-400"
              />

              <span className="text-[9px] text-emerald-300">
                SCOUT READ ONLY
              </span>
            </div>
          )}
        </div>

        {/* CONVERSATION */}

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
                isThinking &&
                activeRequest?.retryMessageId === message.id
              }
              onOpen={handleOpenPath}
              openingPath={openingPath}
              onSpeak={handleSpeak}
              speakingMessageId={speakingMessageId}
              speechError={
                speechErrorMessageId === message.id
                  ? speechError
                  : null
              }
            />
          ))}

          {/* PROCESSING INDICATOR */}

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
                    {activeRequest?.operation === "launch_chrome"
                      ? "OPERATOR IS WORKING"
                      : "SCOUT IS WORKING"}
                  </p>

                  <p className="mt-1 break-words text-[11px] text-slate-400">
                    {activeRequest?.operation === "launch_chrome"
                      ? "Preparing your Chrome request..."
                      : activeRequest?.operation === "local_folders"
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

        {/* MODE SELECTOR */}

        <div className="mt-5">
          <div className="mb-2 flex items-center justify-between gap-3">
            <p className="text-[10px] font-semibold tracking-wider text-slate-400">
              SELECT INTELLIGENCE MODE
            </p>

            <span className="text-right text-[9px] text-slate-600">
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
                  onClick={() => setMode(id)}
                  disabled={isThinking}
                  aria-pressed={selected}
                  className={`flex items-center justify-center gap-2 rounded-lg border p-3 transition disabled:cursor-not-allowed disabled:opacity-50 ${selected
                    ? "border-cyan-400/30 bg-cyan-400/[0.08] text-cyan-300"
                    : "border-white/[0.06] text-slate-400 hover:bg-white/[0.04]"
                    }`}
                >
                  <Icon size={15} />

                  <span className="text-[10px] font-semibold">
                    {label}
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        {/* COMMAND INPUT */}


        {/* COMMAND INPUT + IMAGE ATTACHMENT */}

        <form
          onSubmit={handleSubmit}
          className="mx-auto mt-4 max-w-3xl space-y-3 rounded-xl border border-white/[0.09] bg-[#080E18] p-3 transition focus-within:border-cyan-400/40 focus-within:shadow-[0_0_25px_rgba(0,217,255,0.04)]"
        >
          {/* HIDDEN IMAGE PICKER */}
          <input
            ref={imageInputRef}
            type="file"
            accept="image/png,image/jpeg"
            onChange={handleImageSelect}
            className="hidden"
            aria-label="Choose screenshot"
            disabled={isThinking || imageAnalysisLoading}
          />

          {/* SCREENSHOT PREVIEW */}
          {selectedImage && imagePreview && (
            <div className="rounded-lg border border-cyan-400/20 bg-cyan-400/[0.04] p-3">
              <div className="flex items-start gap-3">
                <img
                  src={imagePreview}
                  alt="Screenshot preview"
                  className="h-20 w-28 rounded-lg border border-white/10 object-cover"
                />

                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 text-cyan-300">
                    <ImageIcon size={15} />
                    <span className="text-xs font-semibold">
                      SCREENSHOT ATTACHED
                    </span>
                  </div>

                  <p className="mt-1 truncate text-xs text-slate-300">
                    {selectedImage.name}
                  </p>

                  <p className="mt-1 text-[10px] text-slate-500">
                    {(selectedImage.size / (1024 * 1024)).toFixed(2)} MB
                  </p>
                </div>

                <button
                  type="button"
                  onClick={handleRemoveImage}
                  disabled={imageAnalysisLoading}
                  aria-label="Remove screenshot"
                  className="rounded-lg p-2 text-slate-400 transition hover:bg-red-400/10 hover:text-red-300 disabled:opacity-40"
                >
                  <X size={17} />
                </button>
              </div>

              {/* CLOUD CONSENT */}
              <label className="mt-3 flex cursor-pointer items-start gap-2 border-t border-white/[0.07] pt-3">
                <input
                  type="checkbox"
                  checked={cloudConsent}
                  onChange={(event) => {
                    setCloudConsent(event.target.checked);
                    setImageError(null);
                  }}
                  disabled={imageAnalysisLoading}
                  className="mt-0.5 h-4 w-4 accent-cyan-400"
                />

                <span className="text-[11px] leading-relaxed text-slate-300">
                  I approve sending this screenshot to the configured
                  external vision AI provider for analysis.
                  <span className="mt-1 block text-[10px] text-slate-500">
                    The image will not be uploaded until I submit it
                    with this permission enabled.
                  </span>
                </span>
              </label>
            </div>
          )}

          {/* ERROR MESSAGE */}
          {imageError && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-lg border border-red-400/20 bg-red-400/[0.06] p-3 text-xs text-red-300"
            >
              <AlertCircle size={15} className="mt-0.5 shrink-0" />
              <span>{imageError}</span>
            </div>
          )}

          {/* UPLOAD / ANALYSIS STATUS */}
          {imageAnalysisLoading && (
            <div className="rounded-lg border border-cyan-400/15 bg-cyan-400/[0.04] p-3">
              <div className="flex items-center gap-2 text-xs text-cyan-300">
                <LoaderCircle size={15} className="animate-spin" />
                IRIS is analyzing your screenshot...
              </div>

              <div className="mt-3 h-1 overflow-hidden rounded-full bg-white/[0.06]">
                <div className="h-full w-1/3 animate-pulse rounded-full bg-cyan-400" />
              </div>

              <p className="mt-2 text-[10px] text-slate-500">
                Keep IRIS running while analysis completes.
              </p>
            </div>
          )}

          {/* INPUT ROW */}
          <div className="flex items-center gap-2">
            <div className="pl-1 text-cyan-400">
              <Radio size={17} />
            </div>

            {/* ATTACHMENT BUTTON */}
            <button
              type="button"
              onClick={() => imageInputRef.current?.click()}
              disabled={isThinking || imageAnalysisLoading}
              aria-label="Attach screenshot"
              title="Attach PNG or JPEG screenshot"
              className="rounded-lg p-3 text-slate-400 transition hover:bg-cyan-400/10 hover:text-cyan-300 disabled:cursor-not-allowed disabled:opacity-40"
            >
              <Paperclip size={18} />
            </button>

            {/* TEXT INPUT */}
            <input
              ref={inputRef}
              value={command}
              onChange={(event) => {
                setCommand(event.target.value);
                if (imageError) setImageError(null);
              }}
              disabled={isThinking || imageAnalysisLoading}
              placeholder={
                selectedImage
                  ? "Describe what you want IRIS to investigate..."
                  : `Ask IRIS or Scout to ${mode}...`
              }
              aria-label="Enter a request for IRIS"
              className="min-w-0 flex-1 bg-transparent px-2 py-3 text-sm text-white outline-none placeholder:text-slate-600 disabled:opacity-50"
            />

            {/* SUBMIT */}
            <button
              type="submit"
              disabled={
                (!command.trim() && !selectedImage) ||
                isThinking ||
                imageAnalysisLoading
              }
              aria-label="Submit request"
              className="rounded-lg bg-cyan-400 p-3 text-[#06101A] transition hover:bg-cyan-300 disabled:cursor-not-allowed disabled:opacity-30"
            >
              {isThinking || imageAnalysisLoading ? (
                <LoaderCircle size={17} className="animate-spin" />
              ) : (
                <ArrowUp size={17} />
              )}
            </button>
          </div>
        </form>


        {/* FOOTER */}

        <div className="mt-3 flex flex-wrap items-center justify-center gap-x-4 gap-y-2 text-[9px] tracking-wider text-slate-600">
          <span>ENTER TO SUBMIT</span>

          <span className="text-slate-700">•</span>

          <span>SCOUT IS READ-ONLY</span>

          <span className="text-slate-700">•</span>

          <span>FISH AUDIO SPEECH OUTPUT</span>
        </div>
      </div>
    </section>
  );
}

export default AssistantPanel;
