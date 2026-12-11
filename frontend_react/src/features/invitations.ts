import { z } from 'zod'

const email = z.email()
export const splitEmails = (value: string) => value.split(/[,;\n]/).map((email) => email.trim()).filter(Boolean)

export const inviteFields = z.object({
  role_name: z.string().trim().min(1, 'Enter the role title.'),
  job_description: z.string().trim().min(1, 'Enter the job description.'),
  emails: z.string().superRefine((value, context) => {
    const items = splitEmails(value)
    if (!items.length) context.addIssue({ code: 'custom', message: 'Enter at least one candidate email.' })
    if (items.some((item) => !email.safeParse(item).success)) {
      context.addIssue({ code: 'custom', message: 'Enter valid email addresses separated by commas or new lines.' })
    }
    if (new Set(items.map((item) => item.toLowerCase())).size !== items.length) {
      context.addIssue({ code: 'custom', message: 'Remove duplicate email addresses before creating invitations.' })
    }
  }),
})

export function invitationLink(id: string, origin: string) {
  const link = new URL('/candidate.html', origin)
  link.searchParams.set('token', id)
  return link.href
}

export function csvField(value: string) {
  const safe = /^[\s]*[=+@-]|^[\t\r\n]/.test(value) ? "'" + value : value
  return '"' + safe.replaceAll('"', '""') + '"'
}
