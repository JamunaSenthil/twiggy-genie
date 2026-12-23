import React, { useEffect, useState } from "react";
import { Bot, ChevronDown, ChevronRight, Loader2, Send, Sparkles, Terminal } from "lucide-react";
import { api } from "../api";
import { ChatMessage, ToolCallRecord } from "../types";

interface GenieChatProps {
  token: string;
  onActionCompleted: () => void;
}

const SUGGESTIONS = [
  "order something spicy under 350",
  "make it two",
  "view cart",
  "confirm",
  "track my order",
];

export const GenieChat: React.FC<GenieChatProps> = ({ token, onActionCompleted }) => {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: "welcome",
      role: "assistant",
      content:
        "Hi! I'm Twiggy Genie. Tell me what you'd like to eat, and I'll search safe options, manage your cart, preview your order, and wait for your confirmation.",
      tool_calls: [],
    },
  ]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [expandedTools, setExpandedTools] = useState<Record<string, boolean>>({});
  const [sessionId] = useState("web-session-1");
  const [aiMode, setAiMode] = useState<string>("mock");

  useEffect(() => {
    api
      .getHealth()
      .then((h) => {
        if (h?.ai_provider) setAiMode(h.ai_provider);
      })
      .catch(() => {});
  }, []);

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || streaming) return;
    setInput("");

    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: "user",
      content: trimmed,
    };
    const assistantId = `a-${Date.now()}`;
    setMessages((prev) => [
      ...prev,
      userMsg,
      { id: assistantId, role: "assistant", content: "", tool_calls: [] },
    ]);
    setStreaming(true);

    try {
      const collectedTools: ToolCallRecord[] = [];
      await api.streamChat(
        token,
        trimmed,
        sessionId,
        (tc) => {
          collectedTools.push(tc);
          setMessages((prev) =>
            prev.map((m) => (m.id === assistantId ? { ...m, tool_calls: [...collectedTools] } : m))
          );
        },
        (chunk) => {
          setMessages((prev) =>
            prev.map((m) => (m.id === assistantId ? { ...m, content: m.content + chunk } : m))
          );
        },
        (donePayload) => {
          if (donePayload.provider) setAiMode(donePayload.provider);
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId
                ? {
                    ...m,
                    content: donePayload.reply,
                    tool_calls: donePayload.tool_calls,
                    provider: donePayload.provider,
                  }
                : m
            )
          );
          onActionCompleted();
        }
      );
    } catch (err) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantId
            ? { ...m, content: `Error: ${err instanceof Error ? err.message : "Failed"}` }
            : m
        )
      );
    } finally {
      setStreaming(false);
    }
  };

  return (
    <div className="flex h-[min(580px,75vh)] min-h-[480px] flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="flex items-center justify-between gap-3 bg-[#172033] px-4 py-3.5 text-white">
        <div className="flex items-center gap-2">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#F97316]">
            <Sparkles className="h-5 w-5 text-white" />
          </div>
          <div>
            <h2 className="font-bold text-[15px] sm:text-[16px]">Genie, your food assistant</h2>
            <p className="text-[11px] text-slate-300">Here to make ordering easier</p>
          </div>
        </div>
        <span
          className={`inline-flex shrink-0 items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-semibold ${
            aiMode === "mock"
              ? "border-amber-300/30 bg-amber-400/15 text-amber-200"
              : "border-white/15 bg-white/10 text-emerald-200"
          }`}
        >
          <span
            className={`h-1.5 w-1.5 rounded-full ${
              aiMode === "mock" ? "bg-amber-400" : "bg-emerald-400"
            }`}
          />
          {aiMode === "mock" ? "Mock Mode" : `Live AI (${aiMode})`}
        </span>
      </div>

      <div aria-live="polite" aria-relevant="additions text" className="flex-1 space-y-3.5 overflow-y-auto bg-[#fffaf5] p-3.5 sm:p-4">
        {messages.map((m) => {
          const isOpen = expandedTools[m.id] ?? false;
          return (
            <div key={m.id} className={`flex flex-col ${m.role === "user" ? "items-end" : "items-start"}`}>
              <div
                className={`max-w-[90%] rounded-2xl px-4 py-3 text-[14px] leading-relaxed whitespace-pre-wrap shadow-sm ${
                  m.role === "user"
                    ? "bg-[#F97316] text-white font-medium"
                      : "border border-slate-200 bg-white text-[#172033]"
                }`}
              >
                {m.role === "assistant" && (
                  <div className="flex items-center gap-1.5 text-[12px] text-slate-600 mb-1 font-semibold">
                    <Bot className="w-4 h-4 text-[#F97316]" />
                    <span>Genie {m.provider ? `(${m.provider})` : ""}</span>
                  </div>
                )}
                {m.content || (streaming ? <span className="inline-flex items-center gap-2 text-slate-600"><Loader2 className="h-4 w-4 animate-spin" />Thinking through your request…</span> : "")}
              </div>

              {m.role === "assistant" && m.tool_calls && m.tool_calls.length > 0 && (
                <div className="mt-1.5 max-w-[90%] w-full">
                  <button
                    type="button"
                    onClick={() => setExpandedTools((p) => ({ ...p, [m.id]: !isOpen }))}
                    className="flex items-center gap-1.5 text-[13px] font-semibold text-[#172033] hover:text-[#F97316] transition"
                  >
                    {isOpen ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
                    <Terminal className="w-3.5 h-3.5 text-[#F97316]" />
                    {m.tool_calls.length} MCP Tool Call{m.tool_calls.length > 1 ? "s" : ""}
                  </button>
                  {isOpen && (
                    <div className="mt-1.5 space-y-1.5 bg-[#172033] text-slate-100 rounded-xl p-3 text-[12px] font-mono overflow-x-auto">
                      {m.tool_calls.map((tc, idx) => (
                        <div key={idx} className="border-b border-slate-700 last:border-0 pb-1.5 last:pb-0">
                          <div className="text-orange-300 font-semibold">
                            {tc.tool}({JSON.stringify(tc.arguments)})
                          </div>
                          {tc.error ? (
                            <div className="text-red-300 mt-0.5">Error: {tc.error}</div>
                          ) : (
                            <div className="text-slate-300 mt-0.5 truncate max-w-full">
                              Result: {JSON.stringify(tc.result).slice(0, 220)}
                              {JSON.stringify(tc.result).length > 220 ? "..." : ""}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>

      <div className="flex flex-wrap gap-1.5 border-t border-slate-200 bg-white px-3.5 pt-2.5">
        {SUGGESTIONS.map((s) => (
          <button
            key={s}
            type="button"
            onClick={() => sendMessage(s)}
          disabled={streaming}
          className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-[11px] font-semibold text-[#172033] transition hover:border-orange-200 hover:bg-orange-50 hover:text-[#C2410C] disabled:cursor-not-allowed disabled:opacity-50 sm:text-[12px]"
          >
            {s}
          </button>
        ))}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendMessage(input);
        }}
        className="flex gap-2 bg-white p-3.5"
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          aria-label="Message Genie AI"
          placeholder="Ask Genie (e.g., 'spicy veg dosa under 350')..."
          className="min-w-0 flex-1 rounded-xl border border-slate-300 px-3.5 py-2.5 text-[14px] text-[#172033] placeholder:text-slate-500 focus:border-[#F97316]"
        />
        <button
          type="submit"
          aria-label="Send message"
          disabled={streaming || !input.trim()}
          className="flex min-h-11 min-w-11 items-center justify-center rounded-xl bg-[#F97316] text-white transition hover:bg-[#EA580C] disabled:cursor-not-allowed disabled:opacity-50"
        >
          <Send className="w-4 h-4" />
        </button>
      </form>
      <p className="border-t border-slate-100 px-4 pb-3 text-center text-[11px] leading-4 text-slate-600">
        Genie prepares a cart preview. An order is only placed after you confirm.
      </p>
    </div>
  );
};
