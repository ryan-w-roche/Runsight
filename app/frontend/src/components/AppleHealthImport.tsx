"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import type { RunsSource } from "@/lib/api";

// Where the browser uploads directly. Use localhost, not 127.0.0.1, so the viewer cookie is shared with this site.
const UPLOAD_URL = process.env.NEXT_PUBLIC_UPLOAD_URL ?? "http://localhost:8001";

const BUTTON =
  "rounded-md border border-border bg-surface-muted px-4 py-2 text-sm font-semibold text-foreground hover:bg-surface disabled:opacity-60";

export default function AppleHealthImport() {
  const router = useRouter();
  const [status, setStatus] = useState<RunsSource | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  async function loadStatus() {
    try {
      const response = await fetch("/api/imports/source", { cache: "no-store" });
      if (response.ok) setStatus((await response.json()) as RunsSource);
    } catch {
      setStatus(null);
    }
  }

  useEffect(() => {
    let active = true;
    fetch("/api/imports/source", { cache: "no-store" })
      .then((response) => (response.ok ? (response.json() as Promise<RunsSource>) : null))
      .then((data) => {
        if (active && data) setStatus(data);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  async function upload() {
    if (!file) return;
    setBusy(true);
    setMessage("Importing. Large exports can take a minute…");
    try {
      const form = new FormData();
      form.append("file", file);
      // Sent straight to the backend. Large exports fail through the Next.js dev proxy.
      const response = await fetch(`${UPLOAD_URL}/imports/apple-health`, {
        method: "POST",
        body: form,
        credentials: "include",
      });
      const body = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(body.detail ?? `Import failed (HTTP ${response.status})`);
      setMessage(`Imported ${body.imported} running workouts. You are now viewing your import.`);
      setFile(null);
      await loadStatus();
      router.refresh();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Import failed.");
    } finally {
      setBusy(false);
    }
  }

  async function switchSource(source: "runs" | "imported") {
    setBusy(true);
    setMessage(null);
    try {
      const response = await fetch("/api/imports/source", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ source }),
      });
      if (!response.ok) throw new Error(`Switch failed (HTTP ${response.status})`);
      await loadStatus();
      router.refresh();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Switch failed.");
    } finally {
      setBusy(false);
    }
  }

  const showingImport = status?.source === "imported";

  return (
    <section className="space-y-5">
      <div className="rounded-md border border-border bg-surface p-4 text-sm">
        <p className="font-semibold">
          Showing: {showingImport ? `Your Apple Health import (${status?.importedCount ?? 0} runs)` : "Demo data"}
        </p>
        {status && status.importedCount > 0 && (
          <button
            type="button"
            onClick={() => switchSource(showingImport ? "runs" : "imported")}
            disabled={busy}
            className={`mt-3 ${BUTTON}`}
          >
            {showingImport ? "Show demo data instead" : "Show my Apple Health import instead"}
          </button>
        )}
      </div>

      <div className="space-y-3">
        <label className="block text-sm font-semibold" htmlFor="apple-health-file">
          Apple Health export (export.zip)
        </label>
        <input
          id="apple-health-file"
          type="file"
          accept=".zip,.xml"
          disabled={busy}
          onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          className="block text-sm text-foreground file:mr-3 file:rounded-md file:border file:border-border file:bg-surface-muted file:px-4 file:py-2 file:text-sm file:font-semibold file:text-foreground hover:file:bg-surface disabled:opacity-60"
        />
        <p className="text-xs text-muted">
          Only this browser sees your import, and each new upload replaces the previous one. Other visitors keep seeing the demo data.
        </p>
        <button type="button" onClick={upload} disabled={busy || !file} className={BUTTON}>
          {busy ? "Importing…" : "Import export"}
        </button>
      </div>

      {message && <p role="status" className="text-sm text-muted">{message}</p>}
    </section>
  );
}
