import { getMyCourses, questionsParams } from "@/app/questions/data";
import { CourseFilter } from "@/components/community/course-filter";
import { getMe } from "@/lib/auth/me";

/** Top bar of "Otázky komunity": the "Predmet:" filter. */
export default async function QuestionsHeader({ searchParams }: {
  searchParams: Promise<{ course?: string | string[]; tab?: string | string[] }>;
}) {
  const me = await getMe();
  if (!me) return null;
  const { courseId, tab } = questionsParams(await searchParams);
  const loaded = await getMyCourses(me, courseId).catch(() => null);
  // An unknown course: the page says so and links to all courses.
  if (!loaded || (courseId && !loaded.courses.some(({ id }) => id === courseId))) return null;
  return <CourseFilter courses={loaded.courses} courseId={courseId} tab={tab} />;
}
