import { useEffect, useState, type ReactNode } from "react";
import { parseTabKey, splitWorkspaceId, useStore, type AiMode } from "../../store";
import { CheckpointView, FileEditor } from "./FileEditor";
import { ReportView, TAB_ICON, useTabTitle } from "./EditorArea";
import { CommitView, VcsDiffView } from "./VcsViews";
import { draggedItem, readDrag, useDropZone, type DragItem } from "../../dnd";
import { SidePdf } from "../../pdf/SidePdf";
import { SessionChat } from "../session/SessionChat";
import { SideChat } from "../session/SideChat";
import { SidePanel } from "../SidePanel";
import { FileText, X } from "lucide-react";
import { EmptyState } from "../ui";
import { Icon } from "./icons";
import { BrowserView } from "./BrowserView";
import { openBrowser } from "../../browserStore";
import { useSessions } from "../../sessionStore";
import { ThreadsHeadActions, ThreadsView } from "./ThreadsView";

const MODES: { id: AiMode; icon: string; en: string; zh: string }[] = [
  { id: "agent", icon: "agent", en: "Agent", zh: "智能体" },
  { id: "threads", icon: "threads", en: "Threads", zh: "对话列表" },
  { id: "tools", icon: "tools", en: "Tools", zh: "论文工具" },
  { id: "browser", icon: "browser", en: "Browser", zh: "浏览器" },
  { id: "preview", icon: "preview", en: "Preview", zh: "预览" },
];

function NeedsPaper() {
  const zh = useStore((s) => s.uiLang) === "zh";
  return (
    <EmptyState
      icon={<FileText size={20} />}
      title={zh ? "先打开一篇论文" : "Open a paper first"}
      hint={zh ? "论文工具针对当前打开的论文工作。" : "The paper tools work on the paper in the active tab."}
    />
  );
}

/** The agent thread, with its side chat docked below when open. */
function AgentSlot() {
  const open = useStore((s) => s.sideChatOpen);
  return (
    <div className={`wb-ai-agent${open ? " with-side" : ""}`}>
      <div className="wb-ai-main"><SessionChat /></div>
      {open && <SideChat />}
    </div>
  );
}

function ToolsSlot() {
  const current = useStore((s) => s.current);
  return current ? <SidePanel variant="tools" /> : <NeedsPaper />;
}

/** Every thread (and the inbox), next to the agent chat they open in. */
function ThreadsSlot() {
  return (
    <div className="wb-ai-threads">
      <div className="wb-pane-head"><span className="spacer" /><ThreadsHeadActions /></div>
      <ThreadsView />
    </div>
  );
}

function BrowserSlot() {
  const browserId = useStore((s) => s.browserSessionId);
  const activeId = useSessions((s) => s.activeId);
  const id = browserId || activeId;
  const visible = useStore((s) => s.layout.aiOpen && s.layout.aiMode === "browser");
  const zh = useStore((s) => s.uiLang) === "zh";
  return id ? <BrowserView key={id} sessionId={id} visible={visible} /> : <EmptyState title={zh ? "打开共享浏览器" : "Open the shared browser"} hint={zh ? "输入网址，与智能体一起浏览。" : "Browse a page together with your agent."} action={<button className="gx-btn" onClick={() => void openBrowser()}>{zh ? "打开浏览器" : "Open browser"}</button>} />;
}

/** Ours, and something the right pane can show: any tab, a paper, or a (non-folder) workspace file. */
export function acceptsPreviewDrop() {
  const it = draggedItem();
  return !!it && (it.type === "tab" || it.type === "paper" || (it.type === "file" && !it.dir));
}

export const previewDropEffect = (): "copy" | "move" => (draggedItem()?.type === "tab" ? "move" : "copy");

export function openDroppedInPreview(it: DragItem | null) {
  if (!it) return;
  const st = useStore.getState();
  if (it.type === "tab") st.openSidePreviewTab(it.key);
  else if (it.type === "paper") st.openSidePreviewTab(`paper:${it.id}`);
  else if (it.type === "file" && !it.dir) st.openSidePreview(it.project, it.path);
}

/** Workspace files (Markdown, PDF, images, documents…) opened beside the main editor. */
function PreviewSlot() {
  const ids = useStore((s) => s.sidePreviews);
  const active = useStore((s) => s.sidePreviewActive);
  const setActive = useStore((s) => s.setSidePreviewActive);
  const close = useStore((s) => s.closeSidePreview);
  const paneVisible = useStore((s) => s.layout.aiOpen && s.layout.aiMode === "preview");
  const zh = useStore((s) => s.uiLang) === "zh";
  const shown = active && ids.includes(active) ? active : ids[0];
  return (
    <div className="wb-ai-preview">
      {!ids.length ? (
        <EmptyState
          icon={<FileText size={20} />}
          title={zh ? "把文件拖到这里" : "Drop a file here"}
          hint={zh ? "从主栏标签页、文件树或论文库把任意文件拖进来，就会在这里像主栏一样打开。" : "Drag any tab, workspace file or paper here to open it beside the main editor."}
        />
      ) : (
        <>
          <div className="wb-preview-tabs" role="tablist">
            {ids.map((key) => (
              <PreviewTab key={key} tabKey={key} on={key === shown} onPick={() => setActive(key)} onClose={() => close(key)} />
            ))}
          </div>
          <div className="wb-preview-body">
            {ids.map((key) => <PreviewView key={key} tabKey={key} visible={paneVisible && key === shown} />)}
          </div>
        </>
      )}
    </div>
  );
}

function PreviewTab({ tabKey, on, onPick, onClose }: { tabKey: string; on: boolean; onPick: () => void; onClose: () => void }) {
  const tab = parseTabKey(tabKey);
  const title = useTabTitle(tab);
  const zh = useStore((s) => s.uiLang) === "zh";
  return (
    <div role="tab" aria-selected={on} className={`wb-preview-tab${on ? " on" : ""}`}
      title={tab.kind === "file" ? splitWorkspaceId(tab.id).ref : title}
      onClick={onPick} onAuxClick={(e) => { if (e.button === 1) onClose(); }}>
      <Icon name={TAB_ICON[tab.kind] || "file"} size={12} />
      <span>{title}</span>
      <button type="button" className="wb-preview-close" title={zh ? "关闭" : "Close"}
        onClick={(e) => { e.stopPropagation(); onClose(); }}>
        <X size={11} />
      </button>
    </div>
  );
}

/** The same view the main editor shows for this tab kind. */
function PreviewView({ tabKey, visible }: { tabKey: string; visible: boolean }) {
  const { kind, id } = parseTabKey(tabKey);
  if (kind === "file") return <FileEditor id={id} placement="side" visible={visible} />;
  if (kind === "run") return <ReportView runId={id} visible={visible} />;
  if (kind === "checkpoint") return <CheckpointView id={id} visible={visible} />;
  if (kind === "vcsdiff") return <VcsDiffView id={id} visible={visible} />;
  if (kind === "commit") return <CommitView id={id} visible={visible} />;
  if (kind === "paper") return <SidePdf id={id} visible={visible} />;
  return null;
}

/** Default slot contents. The pane itself is only a container, so any slot can
 *  be swapped (e.g. a session-based agent chat) without touching the layout. */
export const DEFAULT_AI_SLOTS: Record<AiMode, () => ReactNode> = {
  agent: () => <AgentSlot />,
  threads: () => <ThreadsSlot />,
  tools: () => <ToolsSlot />,
  browser: () => <BrowserSlot />,
  preview: () => <PreviewSlot />,
};

export function AiPane({ slots = DEFAULT_AI_SLOTS, onClose }: { slots?: Record<AiMode, () => ReactNode>; onClose?: () => void }) {
  const mode = useStore((s) => s.layout.aiMode);
  const setLayout = useStore((s) => s.setLayout);
  const current = useStore((s) => s.current);
  const zh = useStore((s) => s.uiLang) === "zh";
  const drop = useDropZone(acceptsPreviewDrop, (e) => openDroppedInPreview(readDrag(e)), previewDropEffect);
  // Panes stay mounted after first use so scroll position and in-flight work survive switches.
  const [visited, setVisited] = useState<Set<AiMode>>(() => new Set([mode]));
  useEffect(() => {
    setVisited((v) => (v.has(mode) ? v : new Set(v).add(mode)));
  }, [mode]);

  return (
    <div className={`wb-ai${drop.over ? " drop-over" : ""}`} data-ai-pane tabIndex={-1} {...drop.props}>
      <div className="wb-ai-head">
        <div className="wb-ai-tabs" role="tablist">
          {MODES.map((m) => (
            <button
              key={m.id}
              role="tab"
              aria-selected={mode === m.id}
              className={mode === m.id ? "on" : ""}
              onClick={() => setLayout({ aiMode: m.id })}
              title={zh ? m.zh : m.en}
            >
              <Icon name={m.icon} size={14} />
              <span>{zh ? m.zh : m.en}</span>
            </button>
          ))}
        </div>
        <span className="wb-ai-context" title={current?.title}>{mode === "tools" ? current?.title || "" : ""}</span>
        {onClose && (
          <button className="wb-icon-btn" title={zh ? "收起 AI 面板 (Ctrl+L)" : "Hide AI pane (Ctrl+L)"} onClick={onClose}>
            <Icon name="close" size={14} />
          </button>
        )}
      </div>
      <div className="wb-ai-body">
        {MODES.filter((m) => visited.has(m.id)).map((m) => (
          <div key={m.id} className="wb-ai-slot" style={{ display: mode === m.id ? "flex" : "none" }}>
            {slots[m.id]()}
          </div>
        ))}
      </div>
    </div>
  );
}
