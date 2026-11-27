import { useEffect, useState } from "react";
import { useAiTask } from "../api/aiTasks";
import { sessionsApi } from "../api/harness";
import { useSessions } from "../sessionStore";
import { useStore } from "../store";
import { AgentTaskCard } from "./AgentTaskCard";
import { Markdown } from "./Markdown";

/** AI-generated Deep Paper Note. Personal notes live in PersonalNotesPanel. */
export function NotesPanel() {
  const current = useStore((state) => state.current);
  const outputLanguage = useStore((state) => state.outputLanguage);
  const uiLang = useStore((state) => state.uiLang);
  const [launching, setLaunching] = useState(false);
  const [launchError, setLaunchError] = useState("");
  const T = uiLang === "zh"
    ? {
        run: "快速笔记",
        full: "完整精读",
        starting: "正在启动…",
        regenerate: "↻ 重新生成",
        copy: "⧉ 复制",
        download: "⬇ 下载 .md",
        hint: "完整精读会在聊天中审查图表、校验笔记，并保存到论文工作区。快速笔记仅生成文本。",
      }
    : {
        run: "Quick note",
        full: "Full deep read",
        starting: "Starting…",
        regenerate: "↻ Regenerate",
        copy: "⧉ Copy",
        download: "⬇ Download .md",
        hint: "Full deep read reviews figures, validates the note and saves it in the paper workspace. Quick note generates text only.",
      };
  const key = current ? `notes:${current.id}:${outputLanguage}` : null;
  const { task, running, error, start, restore, cancel } = useAiTask(key);
  useEffect(() => {
    if (!current) return;
    void restore({
      feature_id: "core.notes",
      paper_id: current.id,
      language: outputLanguage,
    });
  }, [key]);
  const raw = task?.result as string | { markdown?: string } | null | undefined;
  const markdown = typeof raw === "string" ? raw : raw?.markdown || "";
  const run = (refresh = false) => {
    if (!current) return;
    void start({
      feature_id: "core.notes",
      paper_id: current.id,
      refresh,
      language: outputLanguage,
    });
  };

  async function fullRead() {
    if (!current || launching) return;
    setLaunching(true);
    setLaunchError("");
    try {
      const { session } = await sessionsApi.deepNote(current.id, outputLanguage);
      const state = useStore.getState();
      state.setMode("glossx");
      state.setAgentProjectId(session.project_id || null);
      await useSessions.getState().refresh();
      useSessions.getState().openThread(session.id);
    } catch (error: unknown) {
      setLaunchError(error instanceof Error ? error.message : String(error));
    } finally {
      setLaunching(false);
    }
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(markdown);
    } catch {
      /* Clipboard access may be unavailable in a restricted webview. */
    }
  }

  function download() {
    const name = `${(current?.title || "deep-paper-note").slice(0, 60)}.md`;
    const blob = new Blob([markdown], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = name;
    document.body.appendChild(anchor);
    anchor.click();
    document.body.removeChild(anchor);
    URL.revokeObjectURL(url);
  }

  return (
    <div className="panel-body">
      <div className="panel-actions">
        <button onClick={() => void fullRead()} disabled={launching || running || !current}>
          {launching ? T.starting : T.full}
        </button>
        <button onClick={() => run(!!markdown)} disabled={running || !current}>
          {markdown ? T.regenerate : T.run}
        </button>
        <button onClick={copy} disabled={running || !markdown}>{T.copy}</button>
        <button onClick={download} disabled={running || !markdown}>{T.download}</button>
      </div>
      <p className="muted">{T.hint}</p>
      {launchError && <div className="error">{launchError}</div>}
      {error && <div className="error">{error}</div>}
      {task && (running || task.status === "failed" || task.status === "cancelled") && (
        <AgentTaskCard
          task={task}
          uiLang={uiLang}
          agent={{
            name: "Deep Note Scholar",
            name_zh: "深度笔记学者",
            icon: "📚",
            messages: {
              generating: { en: "Writing the deep paper note", zh: "正在撰写深度论文笔记" },
            },
          }}
          onCancel={running ? () => void cancel() : undefined}
        />
      )}
      {markdown && <Markdown text={markdown} />}
    </div>
  );
}
