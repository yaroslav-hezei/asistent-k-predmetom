import { chosenCourseId, getTeacherCourses } from "@/app/verification/data";
import { CourseSelect } from "@/components/verification/course-select";
import { getMe } from "@/lib/auth/me";

/** Top bar of "Overovanie": the "Predmet:" select of the teacher's courses. */
export default async function VerificationHeader({ searchParams }: {
  searchParams: Promise<{ course?: string | string[] }>;
}) {
  const me = await getMe();
  if (me?.role !== "vyucujuci") return null;
  const courses = (await getTeacherCourses().catch(() => null))?.data;
  if (!courses?.length) return null;
  const courseId = chosenCourseId(courses, (await searchParams).course);
  // A course the teacher does not verify: the page says so.
  if (!courses.some(({ course }) => course.id === courseId)) return null;
  return <CourseSelect courses={courses} courseId={courseId} />;
}
