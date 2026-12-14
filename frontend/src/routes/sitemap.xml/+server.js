import { api } from '$lib/api.js';

const SITE = 'https://raceread.app';

export async function GET({ fetch }) {
	let races = [];
	let classics = [];
	try {
		races = await api('/api/races', fetch);
	} catch (e) {
		// still serve the static pages if the API is down
	}
	try {
		classics = await api('/api/classics', fetch);
	} catch (e) { /* optional */ }

	const urls = [
		'/',
		'/how',
		'/about',
		'/standings',
		'/season/2026',
		...races.flatMap((r) => [`/race/${r.id}`, `/race/${r.id}/energy`, `/race/${r.id}/telemetry`, `/race/${r.id}/replay`, `/race/${r.id}/compare`, `/race/${r.id}/broadcast`]),
		...classics.flatMap((r) => [`/race/${r.id}`, `/race/${r.id}/replay`]),
	];

	const body =
		'<?xml version="1.0" encoding="UTF-8"?>\n' +
		'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
		urls.map((u) => `\t<url><loc>${SITE}${u}</loc></url>`).join('\n') +
		'\n</urlset>\n';

	return new Response(body, {
		headers: {
			'Content-Type': 'application/xml',
			'Cache-Control': 'public, max-age=3600',
		},
	});
}
