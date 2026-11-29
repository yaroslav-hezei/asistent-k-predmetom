import { getTeacherCourses } from "@/app/verification/data";
import { CoursePicker } from "@/components/course-picker";
import type { ChatSummary, Course } from "@/lib/api/client";
import { getMe } from "@/lib/auth/me";
import { getChatHistory } from "@/lib/chat-history";

/** A teacher's "Moje predmety": the courses they teach (null: not loaded). Undefined for everyone else. */
async function getTaughtCourses(): Promise<Course[] | null | undefined> {
  if ((await getMe())?.role !== "vyucujuci") return undefined;
  const result = await getTeacherCourses().catch(() => null);
  return result?.data ? result.data.map(({ course }) => course) : null;
}

export default async function ChatPage() {
  const [chats, taughtCourses] = await Promise.all([getChatHistory(), getTaughtCourses()]);
  // "Naposledy použité": the latest chat of each course (the history comes newest first).
  const latest = new Map<string, ChatSummary>();
  for (const chat of chats) {
    if (!latest.has(chat.course.id)) latest.set(chat.course.id, chat);
    if (latest.size === 4) break;
  }
  return <CoursePicker recentChats={[...latest.values()]} taughtCourses={taughtCourses} />;
}
