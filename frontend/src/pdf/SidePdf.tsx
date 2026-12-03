import { useEffect, useRef, useState } from "react";
import { getPdfDoc } from "./docCache";

/** A light, read-only PDF view (all pages, fit to width) for the right pane. */
export function SidePdf({ id, visible }: { id: string; visible: boolean }) {
  const host = useRef<HTMLDivElement>(null);
  const [err, setErr] = useState("");
  const [width, setWidth] = useState(0);

  useEffect(() => {
    const el = host.current;
    if (!el) return;
    const ro = new ResizeObserver(() => { if (el.clientWidth) setWidth(Math.round(el.clientWidth)); });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  useEffect(() => {
    const el = host.current;
    if (!el || !visible || !width) return;
    let cancelled = false;
    void (async () => {
      try {
        const doc = await getPdfDoc(id);
        el.innerHTML = "";
        const dpr = window.devicePixelRatio || 1;
        for (let n = 1; n <= doc.numPages && !cancelled; n++) {
          const page = await doc.getPage(n);
          const base = page.getViewport({ scale: 1 });
          const vp = page.getViewport({ scale: ((width - 24) / base.width) * dpr });
          const canvas = document.createElement("canvas");
          canvas.width = vp.width;
          canvas.height = vp.height;
          canvas.style.width = `${vp.width / dpr}px`;
          canvas.style.display = "block";
          canvas.style.margin = "12px auto";
          canvas.style.boxShadow = "0 1px 4px rgba(0,0,0,.18)";
          el.appendChild(canvas);
          await page.render({ canvasContext: canvas.getContext("2d")!, viewport: vp }).promise;
        }
      } catch (e: any) {
        if (!cancelled) setErr(String(e?.message || e));
      }
    })();
    return () => { cancelled = true; };
  }, [id, visible, width]);

  return (
    <div className={`wb-doc${visible ? "" : " hidden"}`} style={{ flexDirection: "column" }}>
      {err && <div className="muted" style={{ padding: 12 }}>{err}</div>}
      <div ref={host} style={{ flex: 1, overflow: "auto" }} />
    </div>
  );
}
