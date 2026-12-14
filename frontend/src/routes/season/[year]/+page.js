import { error } from "@sveltejs/kit";
import { api } from "$lib/api.js";

export async function load({ params, fetch }) {
	let recap;
	try {
		recap = await api(`/api/season/${params.year}`, fetch);
	} catch (e) {
		error(404, "Season recap not available");
	}
	const champ = recap.champion;
	return {
		recap,
		metaTitle: `${recap.season} F1 Season Recap - RaceRead`,
		metaDescription: champ
			? `The ${recap.season} Formula 1 season in data: ${champ.name} ${recap.final ? "champion" : "leads"} with ${champ.wins} wins, race-by-race results, team pace, teammate battles and records.`
			: `The ${recap.season} Formula 1 season in data.`,
	};
}
