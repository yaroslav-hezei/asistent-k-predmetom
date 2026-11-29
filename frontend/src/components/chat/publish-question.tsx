"use client";

import { CircleCheck, Users } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

type QuestionRef = components["schemas"]["QuestionRef"];
type SimilarQuestion = components["schemas"]["SimilarQuestion"];
type Step = "idle" | "editing" | "checking" | "similar" | "publishing";

const MIN = 3;
const MAX = 1000; // the same limits as a question to the assistant

/**
 * "Opýtaj sa ostatných" under a "Neviem" answer: publish the question to "Otázky komunity".
 * First the similar questions of the course (if any) — the answer may already be there — then
 * publish with the "Neviem" message as its source. `published`: the question already published
 * from this message (from the server, so it survives a reload); then only a link is shown.
 */
export function PublishQuestion({ messageId, courseId, question, published }: {
  messageId: string;
  courseId: string;
  question: string | null;
  published: QuestionRef | null;
}) {
  const t = useTranslations("chat");
  const q = useTranslations("questions");
  const router = useRouter();
  const fieldId = useId();
  const [step, setStep] = useState<Step>(question ? "idle" : "editing");
  const [text, setText] = useState(question ?? "");
  const [similar, setSimilar] = useState<SimilarQuestion[]>([]);
  const [error, setError] = useState(false);
  const [done, setDone] = useState<QuestionRef | null>(null);
  const shown = done ?? published;
  const trimmed = text.trim();
  const valid = trimmed.length >= MIN && trimmed.length <= MAX;
  const busy = step === "checking" || step === "publishing";

  if (shown) {
    return (
      <div className="mt-3 flex gap-2.5 rounded-xl border border-line bg-card p-4">
        <CircleCheck size={20} aria-hidden="true" className="mt-0.5 shrink-0 text-ok-text" />
        <div className="min-w-0">
          <p role="status">{t("published")}</p>
          <Link href={`/questions/${encodeURIComponent(shown.id)}`}
            className="mt-1 inline-flex min-h-11 items-center font-medium text-fei-dark hover:underline">
            {t("viewQuestion")}
          </Link>
        </div>
      </div>
    );
  }

  /** "Zverejniť otázku": show the similar questions first; without any, publish at once. */
  async function check() {
    if (!valid || busy) return;
    setError(false);
    setStep("checking");
    try {
      const { data } = await api.POST("/questions/similar", { body: { course_id: courseId, text: trimmed } });
      if (data && data.length > 0) {
        setSimilar(data);
        setStep("similar");
        return;
      }
    } catch {
      // The similar questions only help; publishing works without them.
    }
    await publish();
  }

  async function publish() {
    setError(false);
    setStep("publishing");
    try {
      const { data, response } = await api.POST("/questions", {
        body: { course_id: courseId, text: trimmed, source_message_id: messageId },
      });
      if (data) {
        setDone({ id: data.id, text: data.text });
        router.refresh(); // the chat from the server then has `published_question` too
        return;
      }
      if (response.status === 409) {
        // already published (another tab): the server's chat shows the link
        router.refresh();
        setStep("idle");
        return;
      }
      setError(true);
      setStep(similar.length > 0 ? "similar" : "idle");
    } catch {
      setError(true);
      setStep(similar.length > 0 ? "similar" : "idle");
    }
  }

  function cancel() {
    setText(question ?? "");
    setSimilar([]);
    setError(false);
    setStep(question ? "idle" : "editing");
  }

  return (
    <div className="mt-3 rounded-xl border border-line bg-card p-4">
      <h2 className="flex items-center gap-2 font-semibold">
        <Users size={18} aria-hidden="true" className="shrink-0" />
        {t("askOthers")}
      </h2>
      <p className="mt-1 text-sm text-muted-foreground">{t("askOthersDetail")}</p>

      {step === "editing" && (
        <div className="mt-3 grid gap-1.5">
          <label htmlFor={fieldId} className="text-sm font-medium">{t("questionLabel")}</label>
          <Textarea id={fieldId} value={text} maxLength={MAX} rows={3} autoFocus
            onChange={(event) => setText(event.target.value)} className="text-base md:text-[15px]" />
          <p className="text-right text-xs text-muted-foreground">{t("counter", { length: trimmed.length, limit: MAX })}</p>
        </div>
      )}

      {step === "similar" && (
        <section aria-labelledby={fieldId + "-similar"} className="mt-3">
          <h3 id={fieldId + "-similar"} className="text-sm font-semibold">{t("similarTitle")}</h3>
          <p className="mt-0.5 text-sm text-muted-foreground">{t("similarDetail")}</p>
          <ul className="mt-2 divide-y divide-line rounded-lg border border-line">
            {similar.map((item) => (
              <li key={item.id}>
                <Link href={`/questions/${encodeURIComponent(item.id)}`} className="block rounded-lg px-3 py-2.5 hover:bg-fei-soft">
                  <span className="block font-medium wrap-anywhere">{item.text}</span>
                  <span className="text-[13px] text-muted-foreground">
                    {item.author.nickname} · {q("answers", { count: item.answer_count })}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}

      <div className="mt-3 flex flex-wrap gap-2">
        {step === "similar" ? (
          <>
            <Button onClick={publish} className="min-h-11 whitespace-normal">{t("publishAnyway")}</Button>
            <Button variant="outline" onClick={cancel} className="min-h-11 whitespace-normal">{t("cancel")}</Button>
          </>
        ) : (
          <>
            <Button onClick={check} disabled={!valid || busy} className="min-h-11 whitespace-normal">
              {step === "checking" ? t("checking") : step === "publishing" ? t("publishing") : t("publish")}
            </Button>
            {step === "editing" ? (
              question && <Button variant="outline" onClick={cancel} disabled={busy} className="min-h-11 whitespace-normal">{t("cancel")}</Button>
            ) : (
              <Button variant="outline" onClick={() => setStep("editing")} disabled={busy} className="min-h-11 whitespace-normal">{t("edit")}</Button>
            )}
          </>
        )}
      </div>
      {error && <p role="alert" className="mt-2 text-sm text-destructive">{t("publishError")}</p>}
    </div>
  );
}
