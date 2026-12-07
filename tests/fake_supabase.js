// Stand-in for supabase-js used by tests/test_team.py: an in-memory database on window.__db.
const ok = d => Promise.resolve({ data: d, error: null });
const clone = x => JSON.parse(JSON.stringify(x));
const extra = t => t === 'pp_cards' ? { created_by: window.__who.id, done_at: null, archived: false, act: null, act_by: null, act_at: null } : {};
export function createClient() {
  const db = window.__db;
  const from = t => ({
    select: () => ok(clone(db[t])),
    upsert: rows => { for (const r of rows) { const i = db[t].findIndex(x => x.id === r.id);
      if (i < 0) db[t].push({ created_at: new Date().toISOString(), ...extra(t), ...r }); else Object.assign(db[t][i], r); } return ok(null); },
    insert: rows => { for (const r of rows) db[t].push({ created_at: new Date().toISOString(), author_name: window.__who.name, ...r }); return ok(null); },
    delete: () => ({ in: (k, ids) => { db[t] = db[t].filter(x => !ids.includes(x.id)); return ok(null); } }),
  });
  const rpc = (n, args) => { if (n !== 'pp_set_avatar') return ok(window.__who);
    const m = db.pp_members.find(x => x.id === window.__who.id); if (m) m.avatar = args.a; return ok(null); };
  return { from, rpc,
    auth: { getSession: () => ok({ session: window.__who ? {} : null }), onAuthStateChange() {}, signInWithOAuth() {}, signOut: () => Promise.resolve() },
    channel: () => ({ on() { return this; }, subscribe() { return this; } }) };
}
