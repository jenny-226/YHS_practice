"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const ITEMS = [
  { href: "/", label: "홈" },
  { href: "/registry/", label: "2. 해외제조업소 · 정밀검사" },
];

export default function TopNav() {
  const path = usePathname() || "/";
  return (
    <nav className="nav" aria-label="주 메뉴">
      {ITEMS.map((it) => {
        const active = it.href === "/" ? path === "/" : path.startsWith(it.href.replace(/\/$/, ""));
        return (
          <Link key={it.href} href={it.href} aria-current={active ? "page" : undefined}>
            {it.label}
          </Link>
        );
      })}
    </nav>
  );
}
