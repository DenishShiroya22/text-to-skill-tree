export function lessonExplanation(text: string): string {
  const prose = text.replace(/^\s*source[_ ]sufficient\s*:\s*(?:true|false)\s*$/gim, '').trim()
  // These sections already have their own fields and visible places in the lesson.
  return prose.split(/^\s*(?:#{1,6}\s*|\*\*)?(?:key takeaways|key points|illustrative example)\s*:?\s*(?:\*\*)?\s*$/im)[0].trim()
}
