import { redirect } from "@sveltejs/kit";

// /season always points at the newest recap
export function load() {
	redirect(307, "/season/2026");
}
