import { Link } from 'react-router-dom'

function BrandHeader() {
  return (
    <header className="border-b border-line bg-white">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-3.5 sm:px-8 lg:px-10">
        <a
          aria-label="Kaithangu public notice board"
          className="flex items-center gap-3 rounded-sm focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-forest"
          href="/"
        >
          <span className="grid size-10 place-items-center rounded-xl bg-forest text-lg font-semibold text-white">
            K
          </span>
          <span>
            <span className="block text-base font-semibold leading-tight tracking-tight text-forest-dark">
              Kaithangu
            </span>
            <span className="mt-0.5 block text-[10px] font-medium uppercase tracking-[0.16em] text-muted">
              MVD Digital Notice Board
            </span>
          </span>
        </a>
        <Link
          className="rounded-lg px-3 py-2 text-sm font-semibold text-forest transition-colors hover:bg-sage focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest"
          to="/staff/login"
        >
          Staff sign in
        </Link>
      </div>
    </header>
  )
}

export default BrandHeader
