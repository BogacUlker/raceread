<script>
	import { t, locale } from '$lib/i18n/index.js';
	import { TEAM_COLORS } from '$lib/constants.js';
	import { favoriteDriver } from '$lib/stores/prefs.js';

	let { data } = $props();
	let recap = $derived(data.recap);
	let races = $derived(recap.races || []);
	let drivers = $derived(recap.drivers || []);
	let champ = $derived(recap.champion);
	let consChamp = $derived(recap.constructors?.[0]);
	let n = $derived(recap.numbers || {});
	let rec = $derived(recap.records || {});
	let pace = $derived(recap.team_pace || { teams: [], cells: {}, avg: {} });

	function tc(team) { return TEAM_COLORS[team] || '#6B7280'; }
	let teamOf = $derived(Object.fromEntries(drivers.map((d) => [d.code, d.team])));
	function dc(code) { return tc(teamOf[code]); }
	let raceById = $derived(Object.fromEntries(races.map((r) => [r.id, r])));
	function raceName(id) {
		const r = raceById[id];
		return r ? r.name.replace(/ Grand Prix.*$/, '') : id;
	}

	// ---- results matrix
	function cell(code, rnd) { return recap.matrix?.[code]?.[String(rnd)]; }
	function cellClass(c) {
		if (!c) return 'ss__m--none';
		if (c.dns) return 'ss__m--dns';
		if (!c.c) return 'ss__m--dnf';
		if (c.p === 1) return 'ss__m--p1';
		if (c.p === 2) return 'ss__m--p2';
		if (c.p === 3) return 'ss__m--p3';
		if (c.p <= 10) return 'ss__m--pts';
		return 'ss__m--out';
	}

	// ---- team pace heatmap: 0 % = fastest team that weekend
	const PACE_CAP = 3;
	function paceAlpha(v) {
		if (v == null) return 0;
		return 0.08 + 0.82 * (1 - Math.min(v, PACE_CAP) / PACE_CAP);
	}

	// ---- driver table sorting
	const COLS = [
		{ key: 'points', label: 'season.col_points' },
		{ key: 'wins', label: 'season.col_wins' },
		{ key: 'podiums', label: 'season.col_podiums' },
		{ key: 'poles', label: 'season.col_poles' },
		{ key: 'laps_led', label: 'season.col_laps_led' },
		{ key: 'avg_finish', label: 'season.col_avg_finish', asc: true },
		{ key: 'avg_grid', label: 'season.col_avg_grid', asc: true },
		{ key: 'dnfs', label: 'season.col_dnfs', asc: true },
	];
	let sortKey = $state('points');
	let sorted = $derived.by(() => {
		const col = COLS.find((c) => c.key === sortKey);
		const dir = col?.asc ? 1 : -1;
		return [...drivers].sort((a, b) => {
			const av = a[sortKey], bv = b[sortKey];
			if (av == null) return 1;
			if (bv == null) return -1;
			return av === bv ? a.position - b.position : (av - bv) * dir;
		});
	});

	let tr = $derived($locale === 'tr');
	function fmtGap(s) { return s == null ? 'N/A' : '+' + s.toFixed(3) + 's'; }
	function pct(v) { return v == null ? '' : v.toFixed(2); }
</script>

<svelte:head>
	<title>{recap.season} {$t('season.title')} - RaceRead</title>
</svelte:head>

<div class="ss">
	<div class="ss__head">
		<a href="/" class="ss__back">&larr; {$t('nav.home')}</a>
		<h1 class="ss__title">{recap.season} {$t('season.title')}</h1>
		<p class="ss__sub">
			{#if recap.final}
				{$t('season.final')} &middot; {recap.rounds} {$t('season.races')}
			{:else}
				{$t('season.after_round')} {recap.rounds} / {recap.rounds_scheduled}
			{/if}
		</p>
	</div>

	<!-- Champion -->
	{#if champ}
		<section class="ss__champ" style="--team:{tc(champ.team)}">
			<div class="ss__champ-main">
				<span class="ss__eyebrow">{recap.final ? $t('season.champion') : $t('season.leader')}</span>
				<h2 class="ss__champ-name">{champ.name}</h2>
				<p class="ss__champ-team">{champ.team}</p>
				<p class="ss__champ-margin">
					{champ.points} {$t('season.pts')} &middot; {$t('season.margin_line').replace('{m}', recap.champion_margin).replace('{d}', drivers[1]?.code)}
				</p>
			</div>
			<div class="ss__champ-stats">
				<div><b>{champ.wins}</b><span>{$t('season.col_wins')}</span></div>
				<div><b>{champ.podiums}</b><span>{$t('season.col_podiums')}</span></div>
				<div><b>{champ.poles}</b><span>{$t('season.col_poles')}</span></div>
				<div><b>{champ.laps_led}</b><span>{$t('season.col_laps_led')}</span></div>
			</div>
			{#if consChamp}
				<div class="ss__cons-champ" style="--cteam:{tc(consChamp.name)}">
					<span class="ss__eyebrow">{recap.final ? $t('season.constructors_champion') : $t('season.constructors_leader')}</span>
					<b>{consChamp.name}</b>
					<span class="ss__cons-pts">{consChamp.points} {$t('season.pts')}</span>
				</div>
			{/if}
		</section>
	{/if}

	<!-- Season in numbers -->
	<section class="ss__numbers">
		<div><b>{n.races}</b><span>{$t('season.n_races')}</span></div>
		<div><b>{n.winners}</b><span>{$t('season.n_winners')}</span></div>
		<div><b>{n.pole_sitters}</b><span>{$t('season.n_poles')}</span></div>
		<div><b>{rec.pole_conversion?.value}/{rec.pole_conversion?.of}</b><span>{$t('season.n_pole_wins')}</span></div>
		<div><b>{n.sc_periods}</b><span>{$t('season.n_sc')}</span></div>
		<div><b>{n.vsc_periods}</b><span>{$t('season.n_vsc')}</span></div>
		<div><b>{n.red_flags}</b><span>{$t('season.n_red')}</span></div>
		<div><b>{n.wet_races}</b><span>{$t('season.n_wet')}</span></div>
	</section>

	<!-- Records -->
	<section class="ss__card">
		<h2 class="ss__card-title">{$t('season.records')}</h2>
		<div class="ss__records">
			{#if rec.biggest_margin}
				<a class="ss__rec" href="/race/{rec.biggest_margin.race}" style="--c:{dc(rec.biggest_margin.driver)}">
					<span class="ss__rec-label">{$t('season.rec_biggest')}</span>
					<b class="ss__rec-value">{fmtGap(rec.biggest_margin.value)}</b>
					<span class="ss__rec-sub">{rec.biggest_margin.driver} &gt; {rec.biggest_margin.other} &middot; {raceName(rec.biggest_margin.race)}</span>
				</a>
			{/if}
			{#if rec.closest_finish}
				<a class="ss__rec" href="/race/{rec.closest_finish.race}" style="--c:{dc(rec.closest_finish.driver)}">
					<span class="ss__rec-label">{$t('season.rec_closest')}</span>
					<b class="ss__rec-value">{fmtGap(rec.closest_finish.value)}</b>
					<span class="ss__rec-sub">{rec.closest_finish.driver} &gt; {rec.closest_finish.other} &middot; {raceName(rec.closest_finish.race)}</span>
				</a>
			{/if}
			{#if rec.most_gained}
				<a class="ss__rec" href="/race/{rec.most_gained.race}" style="--c:{dc(rec.most_gained.driver)}">
					<span class="ss__rec-label">{$t('season.rec_gained')}</span>
					<b class="ss__rec-value">+{rec.most_gained.value}</b>
					<span class="ss__rec-sub">{rec.most_gained.driver} P{rec.most_gained.grid} &rarr; P{rec.most_gained.pos} &middot; {raceName(rec.most_gained.race)}</span>
				</a>
			{/if}
			{#if rec.win_from_furthest}
				<a class="ss__rec" href="/race/{rec.win_from_furthest.race}" style="--c:{dc(rec.win_from_furthest.driver)}">
					<span class="ss__rec-label">{$t('season.rec_furthest')}</span>
					<b class="ss__rec-value">P{rec.win_from_furthest.value}</b>
					<span class="ss__rec-sub">{rec.win_from_furthest.driver} &middot; {raceName(rec.win_from_furthest.race)}</span>
				</a>
			{/if}
		</div>
	</section>

	<!-- Race by race -->
	<section class="ss__card">
		<h2 class="ss__card-title">{$t('season.race_by_race')}</h2>
		<ol class="ss__races">
			{#each races as r (r.id)}
				<li>
					<a href="/race/{r.id}" class="ss__race" style="--c:{tc(r.winner_team)}">
						<span class="ss__race-rnd">R{String(r.round).padStart(2, '0')}</span>
						<span class="ss__race-code">{r.code}</span>
						<span class="ss__race-win"><i></i><b>{r.winner}</b><small>{r.winner_grid ? 'P' + r.winner_grid : ''}</small></span>
						<span class="ss__race-gap">{r.margin_s != null ? fmtGap(r.margin_s) : ''}</span>
						<span class="ss__race-pole" title={$t('season.pole')}>{$t('season.pole_short')} <b style="color:{dc(r.pole)}">{r.pole}</b></span>
						<span class="ss__race-flags">
							{#if r.sc}<em class="ss__flag ss__flag--sc">SC{r.sc > 1 ? '×' + r.sc : ''}</em>{/if}
							{#if r.vsc}<em class="ss__flag ss__flag--vsc">VSC{r.vsc > 1 ? '×' + r.vsc : ''}</em>{/if}
							{#if r.red_flags}<em class="ss__flag ss__flag--red">RED</em>{/if}
							{#if r.wet}<em class="ss__flag ss__flag--wet">{$t('season.wet')}</em>{/if}
						</span>
						<span class="ss__race-line">{tr ? r.headline_tr : r.headline_en}</span>
					</a>
				</li>
			{/each}
		</ol>
	</section>

	<!-- Results matrix -->
	<section class="ss__card">
		<h2 class="ss__card-title">{$t('season.results_grid')}</h2>
		<div class="ss__scroll">
			<table class="ss__matrix">
				<thead>
					<tr>
						<th class="ss__m-driver"></th>
						{#each races as r (r.id)}
							<th><a href="/race/{r.id}">{r.code}</a></th>
						{/each}
						<th class="ss__m-pts">{$t('season.col_points')}</th>
					</tr>
				</thead>
				<tbody>
					{#each drivers as d (d.code)}
						<tr class:ss__fav={$favoriteDriver === d.code}>
							<th class="ss__m-driver"><i style="background:{tc(d.team)}"></i>{d.code}</th>
							{#each races as r (r.id)}
								{@const c = cell(d.code, r.round)}
								<td class={cellClass(c)} title={c ? `${d.code} ${r.code}: ${c.dns ? 'DNS' : c.c ? 'P' + c.p : 'DNF'}${c.g ? ' (grid P' + c.g + ')' : ''}` : ''}>
									{c ? (c.dns ? 'NS' : c.c ? c.p : 'R') : ''}
								</td>
							{/each}
							<td class="ss__m-pts">{d.points}</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
		<p class="ss__note">{$t('season.grid_note')}</p>
	</section>

	<!-- Team pace -->
	<section class="ss__card">
		<h2 class="ss__card-title">{$t('season.team_pace')}</h2>
		<p class="ss__lede">{$t('season.team_pace_desc')}</p>
		<div class="ss__scroll">
			<table class="ss__pace">
				<thead>
					<tr>
						<th class="ss__p-team"></th>
						{#each races as r (r.id)}<th>{r.code}</th>{/each}
						<th class="ss__p-avg">{$t('season.avg')}</th>
					</tr>
				</thead>
				<tbody>
					{#each pace.teams as team (team)}
						<tr>
							<th class="ss__p-team"><i style="background:{tc(team)}"></i>{team}</th>
							{#each races as r (r.id)}
								{@const v = pace.cells[team]?.[String(r.round)]}
								<td style="--a:{paceAlpha(v)}" class:ss__p-best={v === 0} title={v != null ? `${team} ${r.code}: +${pct(v)}%` : ''}>
									{v === 0 ? '●' : pct(v)}
								</td>
							{/each}
							<td class="ss__p-avg">+{pct(pace.avg[team])}%</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
		<p class="ss__note">{$t('season.team_pace_note')}</p>
	</section>

	<!-- Teammate battles -->
	<section class="ss__card">
		<h2 class="ss__card-title">{$t('season.teammates')}</h2>
		<div class="ss__h2h">
			{#each recap.teammates || [] as h (h.team)}
				<div class="ss__h2h-team" style="--c:{tc(h.team)}">
					<div class="ss__h2h-head">
						<b>{h.a}</b><span>{h.team}</span><b>{h.b}</b>
					</div>
					{#each [['season.h2h_quali', h.quali], ['season.h2h_race', h.race]] as [label, v]}
						<div class="ss__h2h-row">
							<span class="ss__h2h-n">{v[0]}</span>
							<div class="ss__h2h-bar">
								<div class="ss__h2h-a" style="width:{(v[0] / Math.max(1, v[0] + v[1])) * 100}%"></div>
							</div>
							<span class="ss__h2h-n">{v[1]}</span>
							<span class="ss__h2h-label">{$t(label)}</span>
						</div>
					{/each}
					<div class="ss__h2h-pts">{h.points[0]} &ndash; {h.points[1]} {$t('season.pts')} &middot; {h.races} {$t('season.shared')}</div>
				</div>
			{/each}
		</div>
	</section>

	<!-- Driver season table -->
	<section class="ss__card">
		<h2 class="ss__card-title">{$t('season.driver_table')}</h2>
		<div class="ss__scroll">
			<table class="ss__table">
				<thead>
					<tr>
						<th class="ss__pos">#</th>
						<th>{$t('standings.driver')}</th>
						<th class="ss__num">{$t('season.col_starts')}</th>
						{#each COLS as col (col.key)}
							<th class="ss__num">
								<button class="ss__sort" class:on={sortKey === col.key} onclick={() => (sortKey = col.key)}>{$t(col.label)}</button>
							</th>
						{/each}
					</tr>
				</thead>
				<tbody>
					{#each sorted as d (d.code)}
						<tr class:ss__fav={$favoriteDriver === d.code}>
							<td class="ss__pos">{d.position ?? ''}</td>
							<td class="ss__driver"><i style="background:{tc(d.team)}"></i><b>{d.code}</b><span>{d.name}</span></td>
							<td class="ss__num">{d.starts}</td>
							{#each COLS as col (col.key)}
								<td class="ss__num" class:ss__num--on={sortKey === col.key}>{d[col.key] ?? '-'}</td>
							{/each}
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
		<p class="ss__note">{$t('season.table_note')} <a href="/standings">{$t('nav.standings')} &rarr;</a></p>
	</section>
</div>

<style>
	.ss { color: var(--text-primary); }
	.ss__head { margin: 0.5rem 0 1.5rem; }
	.ss__back { font-family: var(--font-mono); font-size: 11px; color: var(--accent-text); text-decoration: none; letter-spacing: .08em; text-transform: uppercase; }
	.ss__title { font-size: 28px; font-weight: 800; text-transform: uppercase; letter-spacing: -.02em; margin-top: .5rem; }
	.ss__sub { font-family: var(--font-mono); font-size: 11px; color: var(--accent-text); letter-spacing: .1em; text-transform: uppercase; margin-top: 2px; }
	.ss__eyebrow { font-family: var(--font-mono); font-size: 10px; letter-spacing: .14em; text-transform: uppercase; color: var(--text-muted); }

	.ss__card { background: var(--bg-secondary); padding: 1.25rem 1.5rem; margin-bottom: 1rem; border-left: 2px solid transparent; transition: border-color .2s; }
	.ss__card:hover { border-left-color: var(--accent-text); }
	.ss__card-title { display: inline-block; font-family: var(--font-heading); font-size: 11px; font-weight: 900; font-style: italic; color: #fff; background: var(--accent); text-transform: uppercase; letter-spacing: .07em; padding: 3px 12px; margin-bottom: 1rem; }
	.ss__lede { font-size: 13px; color: var(--text-secondary); margin: -.25rem 0 .75rem; max-width: 70ch; }
	.ss__note { font-family: var(--font-mono); font-size: 10px; color: var(--text-muted); margin-top: .75rem; line-height: 1.5; }
	.ss__note a { color: var(--accent-text); }
	.ss__scroll { overflow-x: auto; }

	/* champion */
	.ss__champ { position: relative; display: grid; grid-template-columns: 1fr auto; gap: 1rem 2rem; align-items: end; background: linear-gradient(100deg, color-mix(in srgb, var(--team) 22%, var(--bg-secondary)) 0%, var(--bg-secondary) 60%); border-left: 4px solid var(--team); padding: 1.75rem 1.75rem 1.5rem; margin-bottom: 1rem; }
	.ss__champ-name { font-family: var(--font-heading); font-size: clamp(30px, 5vw, 52px); font-weight: 900; font-style: italic; text-transform: uppercase; letter-spacing: -.02em; line-height: 1; margin: .35rem 0 .3rem; }
	.ss__champ-team { font-family: var(--font-mono); font-size: 12px; color: var(--team); letter-spacing: .1em; text-transform: uppercase; }
	.ss__champ-margin { font-family: var(--font-mono); font-size: 12px; color: var(--text-secondary); margin-top: .6rem; }
	.ss__champ-stats { display: flex; gap: 1.5rem; }
	.ss__champ-stats div, .ss__numbers div { display: flex; flex-direction: column; }
	.ss__champ-stats b { font-family: var(--font-varsity); font-size: 30px; line-height: 1; }
	.ss__champ-stats span, .ss__numbers span { font-family: var(--font-mono); font-size: 10px; color: var(--text-muted); letter-spacing: .08em; text-transform: uppercase; margin-top: 4px; }
	.ss__cons-champ { grid-column: 1 / -1; display: flex; align-items: baseline; gap: .75rem; border-top: 1px solid var(--border); padding-top: .9rem; }
	.ss__cons-champ b { font-family: var(--font-heading); font-weight: 800; text-transform: uppercase; color: var(--cteam); letter-spacing: .03em; }
	.ss__cons-pts { font-family: var(--font-mono); font-size: 11px; color: var(--text-secondary); }

	.ss__numbers { display: grid; grid-template-columns: repeat(8, 1fr); gap: 2px; margin-bottom: 1rem; }
	.ss__numbers div { background: var(--bg-secondary); padding: .9rem 1rem; }
	.ss__numbers b { font-family: var(--font-varsity); font-size: 24px; line-height: 1; }

	/* records */
	.ss__records { display: grid; grid-template-columns: repeat(4, 1fr); gap: 2px; }
	.ss__rec { display: flex; flex-direction: column; gap: 4px; background: var(--bg-card); padding: .9rem 1rem; border-top: 2px solid var(--c); text-decoration: none; color: inherit; transition: background .15s; }
	.ss__rec:hover { background: color-mix(in srgb, var(--c) 10%, var(--bg-card)); text-decoration: none; }
	.ss__rec-label { font-family: var(--font-mono); font-size: 10px; color: var(--text-muted); letter-spacing: .08em; text-transform: uppercase; }
	.ss__rec-value { font-family: var(--font-varsity); font-size: 24px; }
	.ss__rec-sub { font-size: 12px; color: var(--text-secondary); }

	/* race list */
	.ss__races { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 2px; }
	.ss__race { display: grid; grid-template-columns: 40px 44px 96px 84px 82px 1fr; grid-template-rows: auto auto; align-items: center; column-gap: 10px; row-gap: 3px; background: var(--bg-card); border-left: 3px solid var(--c); padding: .55rem .8rem; color: inherit; text-decoration: none; transition: background .15s; }
	.ss__race:hover { background: color-mix(in srgb, var(--c) 8%, var(--bg-card)); text-decoration: none; }
	.ss__race-rnd { font-family: var(--font-mono); font-size: 10px; color: var(--text-muted); }
	.ss__race-code { font-family: var(--font-heading); font-weight: 900; font-style: italic; font-size: 13px; letter-spacing: .04em; }
	.ss__race-win { display: flex; align-items: center; gap: 6px; font-family: var(--font-heading); font-weight: 800; letter-spacing: .04em; }
	.ss__race-win i { width: 8px; height: 8px; background: var(--c); display: inline-block; }
	.ss__race-win small { font-family: var(--font-mono); font-size: 10px; font-weight: 400; color: var(--text-muted); }
	.ss__race-gap, .ss__race-pole { font-family: var(--font-mono); font-size: 11px; color: var(--text-secondary); font-variant-numeric: tabular-nums; }
	.ss__race-flags { display: flex; gap: 4px; flex-wrap: wrap; }
	.ss__flag { font-style: normal; font-family: var(--font-mono); font-size: 9.5px; font-weight: 700; letter-spacing: .05em; padding: 1px 5px; }
	.ss__flag--sc { background: #F5C518; color: #111; }
	.ss__flag--vsc { background: rgba(245,197,24,.18); color: #F5C518; }
	.ss__flag--red { background: var(--accent); color: #fff; }
	.ss__flag--wet { background: rgba(80,160,255,.18); color: #7DB8FF; }
	.ss__race-line { grid-column: 3 / -1; font-size: 12px; color: var(--text-muted); line-height: 1.45; }

	/* results matrix */
	.ss__matrix, .ss__pace { border-collapse: separate; border-spacing: 2px; font-family: var(--font-mono); font-size: 11px; font-variant-numeric: tabular-nums; }
	.ss__matrix th, .ss__pace th { font-size: 9.5px; font-weight: 600; color: var(--text-muted); letter-spacing: .04em; padding: 2px 0 4px; }
	.ss__matrix thead a { color: inherit; text-decoration: none; }
	.ss__matrix thead a:hover { color: var(--accent-text); }
	.ss__m-driver, .ss__p-team { position: sticky; left: 0; z-index: 1; background: var(--bg-secondary); text-align: left; white-space: nowrap; padding-right: 8px !important; font-family: var(--font-heading); font-size: 11.5px !important; font-weight: 800 !important; color: var(--text-primary) !important; }
	.ss__m-driver i, .ss__p-team i, .ss__driver i { width: 3px; height: 12px; display: inline-block; margin-right: 6px; vertical-align: -1px; }
	.ss__matrix td { width: 28px; min-width: 28px; height: 22px; text-align: center; background: var(--bg-card); color: var(--text-muted); }
	.ss__m--p1 { background: #D4AF37 !important; color: #111 !important; font-weight: 700; }
	.ss__m--p2 { background: #B8BEC6 !important; color: #111 !important; font-weight: 700; }
	.ss__m--p3 { background: #B0743C !important; color: #111 !important; font-weight: 700; }
	.ss__m--pts { background: rgba(60, 200, 120, .16) !important; color: #8FE3B0 !important; }
	.ss__m--dnf { background: rgba(225, 6, 0, .14) !important; color: var(--accent-text) !important; }
	.ss__m--dns { background: transparent !important; color: var(--text-muted) !important; outline: 1px dashed var(--border); outline-offset: -1px; font-size: 9px; }
	.ss__m--none { background: transparent !important; }
	.ss__m-pts { text-align: right !important; padding-left: 8px !important; color: var(--text-primary) !important; font-weight: 700; background: transparent !important; }
	tr.ss__fav th, tr.ss__fav td.ss__m-pts { color: #F59E0B !important; }

	/* team pace */
	.ss__pace td { width: 34px; min-width: 34px; height: 22px; text-align: center; font-size: 9.5px; background: rgba(255, 77, 66, var(--a)); color: var(--text-primary); }
	.ss__pace td.ss__p-best { color: #fff; font-size: 11px; }
	.ss__p-avg { text-align: right !important; padding-left: 8px !important; background: transparent !important; white-space: nowrap; color: var(--text-primary) !important; font-weight: 700; }

	/* teammates */
	.ss__h2h { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 2px; }
	.ss__h2h-team { background: var(--bg-card); padding: .8rem 1rem; border-top: 2px solid var(--c); }
	.ss__h2h-head { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: .5rem; }
	.ss__h2h-head b { font-family: var(--font-heading); font-weight: 900; letter-spacing: .05em; }
	.ss__h2h-head span { font-family: var(--font-mono); font-size: 9.5px; color: var(--text-muted); text-transform: uppercase; letter-spacing: .08em; }
	.ss__h2h-row { display: grid; grid-template-columns: 20px 1fr 20px; align-items: center; gap: 6px; margin-top: 4px; position: relative; }
	.ss__h2h-n { font-family: var(--font-mono); font-size: 11px; text-align: center; font-variant-numeric: tabular-nums; }
	.ss__h2h-bar { height: 14px; background: color-mix(in srgb, var(--c) 28%, transparent); }
	.ss__h2h-a { height: 100%; background: var(--c); }
	.ss__h2h-label { position: absolute; left: 50%; transform: translateX(-50%); font-family: var(--font-mono); font-size: 8.5px; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; color: #fff; mix-blend-mode: difference; pointer-events: none; }
	.ss__h2h-pts { font-family: var(--font-mono); font-size: 10px; color: var(--text-muted); margin-top: .5rem; text-align: center; }

	/* driver table */
	.ss__table { width: 100%; border-collapse: collapse; }
	.ss__table th { font-family: var(--font-mono); font-size: 10px; font-weight: 600; color: var(--text-muted); text-transform: uppercase; letter-spacing: .06em; text-align: left; padding: 4px 8px 8px; border-bottom: 1px solid var(--border); white-space: nowrap; }
	.ss__table td { font-size: 13px; padding: 6px 8px; }
	.ss__table tbody tr { background: var(--bg-card); }
	.ss__table tbody tr + tr { border-top: 2px solid var(--bg-primary); }
	.ss__pos { width: 30px; text-align: center !important; font-family: var(--font-varsity); font-size: 12px; }
	.ss__driver { display: flex; align-items: center; gap: 6px; font-family: var(--font-heading); font-weight: 800; letter-spacing: .04em; white-space: nowrap; }
	.ss__driver i { margin-right: 2px; }
	.ss__driver span { color: var(--text-secondary); font-weight: 400; font-family: var(--font-body, inherit); letter-spacing: 0; }
	.ss__num { text-align: right !important; font-family: var(--font-mono); font-variant-numeric: tabular-nums; }
	.ss__num--on { color: var(--text-primary); font-weight: 700; }
	td.ss__num:not(.ss__num--on) { color: var(--text-secondary); }
	.ss__sort { background: none; border: none; padding: 0; font: inherit; color: inherit; letter-spacing: inherit; text-transform: inherit; cursor: pointer; }
	.ss__sort:hover, .ss__sort.on { color: var(--accent-text); }
	tr.ss__fav td { background: rgba(245,158,11,.05); }

	@media (max-width: 1000px) {
		.ss__numbers { grid-template-columns: repeat(4, 1fr); }
		.ss__records { grid-template-columns: repeat(2, 1fr); }
	}
	@media (max-width: 700px) {
		.ss__champ { grid-template-columns: 1fr; }
		.ss__champ-stats { gap: 1rem; }
		.ss__numbers { grid-template-columns: repeat(2, 1fr); }
		.ss__records { grid-template-columns: 1fr; }
		.ss__race { grid-template-columns: 34px 40px 1fr auto; }
		.ss__race-pole, .ss__race-flags { display: none; }
		.ss__race-line { grid-column: 1 / -1; }
		.ss__driver span { display: none; }
	}
</style>
