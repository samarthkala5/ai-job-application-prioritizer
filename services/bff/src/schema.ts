/** Request shapes. The Python API validates again; this stops bad input early. */
import { z } from "zod";

const resume_text = z.string().max(100_000);
const cell = z.string().max(2000).nullable().optional();
const row = z.object({
  Job: cell,
  Company: cell,
  Lane: cell,
  Status: cell,
  "Applied on": cell,
  "Follow up": cell,
  Notes: cell,
  Link: cell,
});
const rows = z.strictObject({ rows: z.array(row).max(1000) });

export const resumeType = z.enum(["pdf", "docx"]);

export const jsonRoutes: Record<string, z.ZodType> = {
  "/api/profile": z.strictObject({ resume_text }),
  "/api/rank": z.strictObject({
    resume_text,
    lanes: z.array(z.string().max(60)).max(40).nullable().optional(),
    job_type: z.string().max(40).optional(),
    region: z.string().max(40).optional(),
    title: z.string().max(200).nullable().optional(),
    add_skills: z.array(z.string().max(60)).max(100).optional(),
  }),
  "/api/rank/cli": z.strictObject({
    resume_text,
    top: z.number().int().min(1).max(100).optional(),
  }),
  "/api/shortlist.csv": z.strictObject({ views: z.array(z.looseObject({})).max(500) }),
  "/api/tracker/metrics": rows,
  "/api/tracker.csv": rows,
};
