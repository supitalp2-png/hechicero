#!/usr/bin/env node
// TICKET-162 — tests de décision de l'enchaînement en fin d'épisode.
// Extrait suiteEnFinEpisode() de web/lecteur/index.html (entre ses marqueurs
// DÉBUT/FIN) et l'exécute : on teste le comportement, pas le texte.
// Usage : node scripts/test_enchainement.js   → code 0 si tout passe.
'use strict';
const fs = require('fs');
const path = require('path');

const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'lecteur', 'index.html'), 'utf8');
const m = /\/\/ ── DÉBUT suiteEnFinEpisode[^\n]*\n([\s\S]*?)\/\/ ── FIN suiteEnFinEpisode/.exec(html);
if (!m) { console.log('KO marqueurs DÉBUT/FIN suiteEnFinEpisode introuvables'); process.exit(1); }
const { suiteEnFinEpisode, LISTES_QUI_ENCHAINENT } =
  new Function(m[1] + '\nreturn { suiteEnFinEpisode, LISTES_QUI_ENCHAINENT };')();

const ep = k => ({ key: k, type: 'episode' });
const radio = k => ({ key: k, type: 'radio' });
const F3 = [ep('a'), ep('b'), ep('c')];
const FR = [ep('a'), radio('r1'), radio('r2'), ep('b'), radio('r3')];
const cas = [
  // [libellé, args, attendu]
  ['podcast : épisode suivant',              [null, null, -1, 2, 10],          { podcast: 3 }],
  ['podcast : dernier épisode → arrêt',      [null, null, -1, 9, 10],          { arret: true }],
  ['podcast : index inconnu → arrêt',        [null, null, -1, -1, 10],         { arret: true }],
  ['nouveautés : élément suivant de la file', ['nouveautes', F3, 0, 7, 10],    { file: 1 }],
  ['nouveautés : ignore le podcast',          ['nouveautes', F3, 1, 9, 10],    { file: 2 }],
  ['nouveautés : fin de liste → arrêt, pas le podcast', ['nouveautes', F3, 2, 3, 10], { arret: true }],
  ['nouveautés : position perdue → arrêt',    ['nouveautes', F3, -1, 3, 10],   { arret: true }],
  ['nouveautés : file vide → podcast',        ['nouveautes', [], -1, 3, 10],   { podcast: 4 }],
  ['file sans liste nommée → podcast',        [null, F3, 0, 3, 10],            { podcast: 4 }],
];
// Favoris (décision 2026-12-22) : enchaînent dans leur liste, webradios sautées.
cas.push(
  ['favoris : liste déclarée comme enchaînée',  [LISTES_QUI_ENCHAINENT.includes('favoris')], [true]],
  ['favoris : élément suivant de la file',      ['favoris', F3, 0, 3, 10], { file: 1 }],
  ['favoris : fin de liste → arrêt',            ['favoris', F3, 2, 3, 10], { arret: true }],
  ['favoris : webradios sautées',               ['favoris', FR, 0, 3, 10], { file: 3 }],
  ['favoris : que des webradios après → arrêt', ['favoris', FR, 3, 3, 10], { arret: true }],
  ['nouveautés : même règle de saut',           ['nouveautes', FR, 0, 3, 10], { file: 3 }],
);

let ko = 0;
for (const [lib, args, attendu] of cas) {
  const obtenu = suiteEnFinEpisode(...args);
  const ok = JSON.stringify(obtenu) === JSON.stringify(attendu);
  if (!ok) ko++;
  console.log(`${ok ? 'OK' : 'KO'} ${lib}${ok ? '' : ` — attendu ${JSON.stringify(attendu)}, obtenu ${JSON.stringify(obtenu)}`}`);
}
console.log(`${cas.length - ko}/${cas.length} OK`);
process.exit(ko ? 1 : 0);
