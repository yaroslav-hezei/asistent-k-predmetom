import { cache } from "react";
import type { TeacherCourse } from "@/lib/api/teacher";
import { serverApi } from "@/lib/api/server";

/** `GET /teacher/courses` with the user's token, once per request: the page and the top bar both need it. */
export const getTeacherCourses = cache(async () => (await serverApi()).GET("/teacher/courses"));

/** The course from the link, else the first one with answers waiting, else the first one. `courses` is not empty. */
export function chosenCourseId(courses: TeacherCourse[], course: string | string[] | undefined) {
  if (typeof course === "string" && course) return course;
  return (courses.find((item) => item.unverified_answers > 0) ?? courses[0]).course.id;
}
