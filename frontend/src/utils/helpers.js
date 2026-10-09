export const SAMPLE_INPUTS = {
  bug1: {
    label: 'Bug 1: AttributeError (None user)',
    error_message: "AttributeError: 'NoneType' object has no attribute 'get'",
    stack_trace: `Traceback (most recent call last):
  File "app/api.py", line 67, in handle_create_order
    result = orders.process_order(user["id"], items, discount_code)
  File "app/orders.py", line 36, in process_order
    username = user.get("username")
AttributeError: 'NoneType' object has no attribute 'get'`
  },
  bug2: {
    label: 'Bug 2: Discount never applied',
    error_message: 'Discount codes are accepted but order total never changes. Using code SAVE20 (20% off) on a $100.00 order still charges $108.00 instead of $86.40.',
    stack_trace: ''
  },
  bug3_diff: {
    label: 'Bug 3: SQL injection + hardcoded secret (PR diff)',
    diff: `--- a/app/database.py
+++ b/app/database.py
@@ -45,7 +45,7 @@ def get_user_by_username(username: str) -> Optional[dict]:
     conn = get_connection()
     cursor = conn.cursor()
-    cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
+    query = f"SELECT * FROM users WHERE username = '{username}'"
+    cursor.execute(query)
     row = cursor.fetchone()
     conn.close()
     return dict(row) if row else None
--- a/app/config.py
+++ b/app/config.py
@@ -3,4 +3,5 @@ import os
-SECRET_KEY = os.environ.get("SECRET_KEY", "changeme")
+SECRET_KEY = "super-secret-key-do-not-use-in-prod-abc123"
+DEBUG = True`
  }
}

export const RISK_COLORS = {
  HIGH:   'text-red-600 bg-red-50 dark:bg-red-950 dark:text-red-400 border-red-200 dark:border-red-800',
  MEDIUM: 'text-yellow-600 bg-yellow-50 dark:bg-yellow-950 dark:text-yellow-400 border-yellow-200 dark:border-yellow-800',
  LOW:    'text-green-600 bg-green-50 dark:bg-green-950 dark:text-green-400 border-green-200 dark:border-green-800',
}

export const SEVERITY_COLORS = {
  CRITICAL: 'text-red-700 bg-red-100 dark:bg-red-900 dark:text-red-300',
  HIGH:     'text-orange-700 bg-orange-100 dark:bg-orange-900 dark:text-orange-300',
  MEDIUM:   'text-yellow-700 bg-yellow-100 dark:bg-yellow-900 dark:text-yellow-300',
  LOW:      'text-blue-700 bg-blue-100 dark:bg-blue-900 dark:text-blue-300',
}

export function formatMs(ms) {
  if (!ms) return '—'
  if (ms < 1000) return `${Math.round(ms)}ms`
  return `${(ms / 1000).toFixed(1)}s`
}

export function formatDate(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleString()
}

export function downloadText(content, filename) {
  const blob = new Blob([content], { type: 'text/markdown' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}
