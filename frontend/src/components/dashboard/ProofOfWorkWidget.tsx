import React from "react";
import { Check, Copy, FileText, Linkedin, ListChecks, Loader2, ScrollText, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { api } from "@/api";
import { ProofOfWorkDraft, ProofOfWorkFormat, ProofOfWorkSource } from "@/types/api";
import { cn } from "@/lib/utils";

const FORMATS: { id: ProofOfWorkFormat; label: string; hint: string; icon: React.ElementType }[] = [
  { id: "weekly_recap", label: "Recap", hint: "What you got done", icon: ListChecks },
  { id: "review_notes", label: "Review notes", hint: "For your performance review", icon: ScrollText },
  { id: "cv_bullets", label: "CV bullets", hint: "Ready for your résumé", icon: FileText },
  { id: "linkedin_post", label: "LinkedIn post", hint: "Share what you built", icon: Linkedin },
];

const RANGES = [
  { id: "7", label: "Last 7 days" },
  { id: "30", label: "Last 30 days" },
  { id: "90", label: "Last 90 days" },
  { id: "all", label: "All time" },
];

// Local calendar date as YYYY-MM-DD (toISOString would shift it to UTC).
const toDateString = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

const rangeToDates = (rangeId: string) => {
  if (rangeId === "all") return {};
  const end = new Date();
  const start = new Date();
  start.setDate(end.getDate() - (Number(rangeId) - 1));
  return { start_date: toDateString(start), end_date: toDateString(end) };
};

const sourceLabel = (s: ProofOfWorkSource) => {
  const what = s.kind === "skill" ? `Skill: ${s.value}` : s.value;
  const short = what.length > 60 ? `${what.slice(0, 57)}…` : what;
  return s.project && s.kind !== "project" ? `${s.project} · ${short}` : short;
};

export const ProofOfWorkWidget = () => {
  const [format, setFormat] = React.useState<ProofOfWorkFormat>("weekly_recap");
  const [range, setRange] = React.useState("7");
  const [draft, setDraft] = React.useState<ProofOfWorkDraft | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [copied, setCopied] = React.useState(false);

  const handleGenerate = async () => {
    setLoading(true);
    setError(null);
    setCopied(false);
    try {
      setDraft(await api.generateProofOfWork({ format, ...rangeToDates(range) }));
    } catch (err) {
      setDraft(null);
      setError(err instanceof Error ? err.message : "Could not generate a draft.");
    } finally {
      setLoading(false);
    }
  };

  const handleCopy = async () => {
    if (!draft) return;
    try {
      await navigator.clipboard.writeText(draft.text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setError("Could not copy. Select the text and copy it manually.");
    }
  };

  const isPost = draft?.format === "linkedin_post";

  return (
    <div className="bg-card/40 rounded-3xl border border-border/40 p-6 space-y-6">
      <div className="space-y-1">
        <h4 className="text-lg font-heading font-black tracking-tight">Turn your progress into proof</h4>
        <p className="text-sm text-muted-foreground">
          Drafted from the milestones and skills NeuraDesk already remembers. Every line links back to a saved memory.
        </p>
      </div>

      {/* Format */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3" role="radiogroup" aria-label="Format">
        {FORMATS.map(({ id, label, hint, icon: Icon }) => (
          <button
            key={id}
            type="button"
            role="radio"
            aria-checked={format === id}
            onClick={() => setFormat(id)}
            className={cn(
              "rounded-2xl border p-4 text-left transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-accent",
              format === id
                ? "border-accent bg-accent/10 shadow-sm"
                : "border-border/60 bg-background/60 hover:border-accent/40",
            )}
          >
            <Icon className={cn("h-4 w-4 mb-2", format === id ? "text-accent" : "text-muted-foreground")} />
            <div className="text-sm font-bold">{label}</div>
            <div className="text-xs text-muted-foreground">{hint}</div>
          </button>
        ))}
      </div>

      {/* Range + action */}
      <div className="flex flex-col sm:flex-row gap-3">
        <Select value={range} onValueChange={setRange}>
          <SelectTrigger className="sm:w-48 rounded-xl bg-background/60" aria-label="Time range">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {RANGES.map((r) => (
              <SelectItem key={r.id} value={r.id}>
                {r.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Button
          onClick={handleGenerate}
          disabled={loading}
          className="bg-accent hover:bg-accent/90 text-white rounded-xl font-bold"
        >
          {loading ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Sparkles className="mr-2 h-4 w-4" />}
          {loading ? "Writing…" : draft ? "Regenerate" : "Generate draft"}
        </Button>
      </div>

      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}

      {/* Empty range */}
      {draft && draft.items.length === 0 && (
        <div className="rounded-2xl border border-dashed border-border/60 p-6 text-sm text-muted-foreground">
          Nothing was saved in this time range yet. Tell NeuraDesk what you worked on in chat, or pick a longer range.
        </div>
      )}

      {/* Draft */}
      {draft && draft.items.length > 0 && (
        <div className="rounded-2xl border border-border/40 bg-background/60 p-5 space-y-4">
          <div className="flex items-center justify-between gap-3">
            <h5 className="font-bold">{draft.title}</h5>
            <Button variant="outline" size="sm" className="rounded-xl" onClick={handleCopy}>
              {copied ? <Check className="mr-2 h-3 w-3 text-green-600" /> : <Copy className="mr-2 h-3 w-3" />}
              {copied ? "Copied" : "Copy"}
            </Button>
          </div>

          <ul className={cn("space-y-4", !isPost && "list-disc pl-5")}>
            {draft.items.map((item, i) => (
              <li key={i} className="space-y-1.5">
                <p className="text-sm leading-relaxed">{item.text}</p>
                <div className="flex flex-wrap gap-1.5">
                  {item.sources.map((s, j) => (
                    <Badge
                      key={j}
                      variant="outline"
                      className="font-normal text-[11px] text-muted-foreground"
                      title={`${s.value}${s.happened_on ? ` (${s.happened_on})` : ""}`}
                    >
                      {sourceLabel(s)}
                    </Badge>
                  ))}
                </div>
              </li>
            ))}
          </ul>

          <p className="text-xs text-muted-foreground">
            Built from {draft.memories_used} saved {draft.memories_used === 1 ? "memory" : "memories"}. The tags under
            each line show where it came from.
            {draft.dropped_items > 0 &&
              ` ${draft.dropped_items} ${draft.dropped_items === 1 ? "line was" : "lines were"} removed because ${
                draft.dropped_items === 1 ? "it" : "they"
              } could not be traced to a memory.`}
          </p>
        </div>
      )}
    </div>
  );
};
