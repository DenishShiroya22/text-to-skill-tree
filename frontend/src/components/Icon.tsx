export function Icon({ name, className = '' }: { name: 'branch' | 'arrow' | 'spark' | 'book' | 'check' | 'refresh'; className?: string }) {
  const paths = {
    branch: <><path d="M12 21V3m0 13L4 8m8 4 8-8" /><circle cx="4" cy="7" r="2" /><circle cx="20" cy="3" r="2" /></>,
    arrow: <><path d="M4 12h16m-6-6 6 6-6 6" /></>,
    spark: <><path d="m12 3 2.3 6.7L21 12l-6.7 2.3L12 21l-2.3-6.7L3 12l6.7-2.3L12 3Z" /></>,
    book: <><path d="M12 5v16m0-16C8 2 4 3 2 4v15c3-1 6-1 10 2 4-3 7-3 10-2V4c-3-1-6-2-10 1Z" /></>,
    check: <path d="m5 12 4 4L19 6" />,
    refresh: <><path d="M20 8a8 8 0 1 0 0 8M20 3v5h-5" /></>,
  }
  return <svg className={className} width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name]}</svg>
}
