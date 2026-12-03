CREATE TABLE IF NOT EXISTS profiles (
  id TEXT PRIMARY KEY,
  recovery_hash TEXT NOT NULL,
  display_name TEXT NOT NULL,
  region_id TEXT NOT NULL,
  country_code TEXT NOT NULL,
  region_label_vi TEXT NOT NULL,
  region_label_it TEXT NOT NULL,
  region_label_en TEXT NOT NULL,
  lat REAL NOT NULL,
  lng REAL NOT NULL,
  age_group TEXT DEFAULT '',
  gender TEXT DEFAULT '',
  avatar_id TEXT NOT NULL DEFAULT 'linh',
  ui_lang TEXT NOT NULL DEFAULT 'vi',
  is_muted INTEGER NOT NULL DEFAULT 0,
  cooked_count INTEGER NOT NULL DEFAULT 0,
  message_count INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  last_seen_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
  id TEXT PRIMARY KEY,
  channel TEXT NOT NULL,
  recipe_id TEXT,
  profile_id TEXT NOT NULL,
  author_name TEXT NOT NULL,
  author_avatar TEXT NOT NULL,
  author_meta_json TEXT NOT NULL DEFAULT '{}',
  region_id TEXT NOT NULL,
  country_code TEXT NOT NULL,
  region_label_vi TEXT NOT NULL,
  region_label_it TEXT NOT NULL,
  region_label_en TEXT NOT NULL,
  lat REAL NOT NULL,
  lng REAL NOT NULL,
  topic_tag TEXT DEFAULT '',
  source_lang TEXT NOT NULL,
  original_text TEXT NOT NULL,
  translations_json TEXT NOT NULL,
  reactions_json TEXT NOT NULL DEFAULT '{}',
  is_deleted INTEGER NOT NULL DEFAULT 0,
  deleted_reason TEXT,
  created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_messages_channel_time
  ON messages(channel, is_deleted, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_messages_recipe_time
  ON messages(recipe_id, is_deleted, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_messages_region_time
  ON messages(region_id, is_deleted, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_profiles_last_seen
  ON profiles(last_seen_at DESC);

CREATE TABLE IF NOT EXISTS cooked_checkins (
  id TEXT PRIMARY KEY,
  recipe_id TEXT NOT NULL,
  profile_id TEXT NOT NULL,
  note_text TEXT DEFAULT '',
  source_lang TEXT DEFAULT 'vi',
  translations_json TEXT DEFAULT '{}',
  created_at TEXT NOT NULL,
  UNIQUE(recipe_id, profile_id)
);

CREATE TABLE IF NOT EXISTS reports (
  id TEXT PRIMARY KEY,
  message_id TEXT NOT NULL,
  reporter_profile_id TEXT,
  reason TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open',
  created_at TEXT NOT NULL,
  resolved_at TEXT
);

CREATE TABLE IF NOT EXISTS site_settings (
  key TEXT PRIMARY KEY,
  value_json TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS admin_audit_logs (
  id TEXT PRIMARY KEY,
  action TEXT NOT NULL,
  target_type TEXT NOT NULL,
  target_id TEXT NOT NULL,
  detail TEXT DEFAULT '',
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS security_events (
  id TEXT PRIMARY KEY,
  event_type TEXT NOT NULL,
  ip_hash TEXT NOT NULL,
  country TEXT DEFAULT '',
  asn TEXT DEFAULT '',
  ua_snippet TEXT DEFAULT '',
  path TEXT DEFAULT '',
  detail TEXT DEFAULT '',
  created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_security_events_time
  ON security_events(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_security_events_ip
  ON security_events(ip_hash, created_at DESC);
