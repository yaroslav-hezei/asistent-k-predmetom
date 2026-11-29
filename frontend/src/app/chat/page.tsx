import { CoursePicker } from "@/components/course-picker";
import type { ChatSummary } from "@/lib/api/client";
import { getChatHistory } from "@/lib/chat-history";

export default async function ChatPage() {
  // "Naposledy použité": the latest chat of each course (the history comes newest first).
  const latest = new Map<string, ChatSummary>();
  for (const chat of await getChatHistory()) {
    if (!latest.has(chat.course.id)) latest.set(chat.course.id, chat);
    if (latest.size === 4) break;
  }
  return <CoursePicker recentChats={[...latest.values()]} />;
}
