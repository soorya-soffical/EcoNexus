import { useRef, type ChangeEvent, type FormEvent, type KeyboardEvent } from "react";
import { ArrowUp, Loader2, Paperclip, Plus } from "lucide-react";

interface PromptPillBarProps {
  prompt: string;
  onPromptChange: (value: string) => void;
  onSubmit: () => void;
  onAttachPdf: (file: File) => Promise<void>;
  running: boolean;
  uploadingPdf: boolean;
  attachedDocName?: string | null;
}

export function PromptPillBar({
  prompt,
  onPromptChange,
  onSubmit,
  onAttachPdf,
  running,
  uploadingPdf,
  attachedDocName,
}: PromptPillBarProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      if (prompt.trim() && !running) {
        onSubmit();
      }
    }
  };

  const handleFormSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (prompt.trim() && !running) {
      onSubmit();
    }
  };

  const handleFileChange = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      await onAttachPdf(file);
    }
    e.target.value = "";
  };

  return (
    <form onSubmit={handleFormSubmit} className="w-full">
      <div className="bg-card border border-borderSubtle focus-within:border-ocean focus-within:ring-4 focus-within:ring-skyOcean/20 rounded-3xl shadow-pill px-3 py-2.5 transition-all">
        {attachedDocName && (
          <div className="px-3 pb-2 flex items-center gap-2 text-xs text-deepOcean">
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-softMint border border-seafoam font-medium">
              <Paperclip className="h-3 w-3 text-successGreen" />
              Context attached: {attachedDocName}
            </span>
          </div>
        )}

        <div className="flex items-end gap-2.5">
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,application/pdf"
            onChange={handleFileChange}
            className="hidden"
          />
          <button
            type="button"
            disabled={uploadingPdf || running}
            onClick={() => fileInputRef.current?.click()}
            title="Attach sustainability PDF to Knowledge Base"
            aria-label="Attach sustainability PDF"
            className="h-10 w-10 rounded-full bg-canvas hover:bg-softMint border border-borderSubtle flex items-center justify-center text-deepOcean transition-colors shrink-0 disabled:opacity-50"
          >
            {uploadingPdf ? (
              <Loader2 className="h-4 w-4 animate-spin text-ocean" />
            ) : (
              <Plus className="h-5 w-5" />
            )}
          </button>

          <textarea
            rows={2}
            value={prompt}
            onChange={(e) => onPromptChange(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={running}
            placeholder="Describe your data center sustainability challenge..."
            className="flex-1 resize-none bg-transparent py-2 px-1 text-sm sm:text-base text-ink placeholder:text-mutedInk focus:outline-none leading-relaxed"
          />

          <button
            type="submit"
            disabled={running || !prompt.trim()}
            className="inline-flex items-center gap-2 h-10 px-5 rounded-full bg-ocean hover:bg-deepOcean disabled:opacity-45 text-white text-sm font-medium transition-colors shrink-0"
          >
            {running ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                <span className="hidden sm:inline">Analysing</span>
              </>
            ) : (
              <>
                <span className="hidden sm:inline">Run Analysis</span>
                <ArrowUp className="h-4 w-4" />
              </>
            )}
          </button>
        </div>
      </div>
      <div className="mt-2 px-4 flex flex-wrap items-center justify-between gap-2 text-[11px] text-mutedInk">
        <span>Press Enter to run analysis · Shift + Enter for a new line</span>
        <span>Use + to attach a PDF to your sustainability knowledge base</span>
      </div>
    </form>
  );
}
