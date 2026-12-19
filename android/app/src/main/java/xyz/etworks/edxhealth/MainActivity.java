package xyz.etworks.edxhealth;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.DocumentsContract;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * EDX-HEALTH for Android. The whole interface is the phone app's own page (server/pwa, packed into the APK), shown
 * in a WebView. This class gives that page the three things a page can't do by itself: reach a hub on plain http
 * from inside an app, keep journal files on the phone, and let the user pick a folder to keep them in.
 *
 * Only the page inside the APK is ever loaded, so nothing from the web can reach the bridge.
 */
public class MainActivity extends Activity {

    private static final String PAGE = "file:///android_asset/index.html";
    private static final int PICK_FOLDER = 7;
    private static final int MAX_REPLY = 32 * 1024 * 1024;
    private static final String PREF_TREE = "sync_tree";

    private WebView web;
    private SharedPreferences prefs;

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        prefs = getSharedPreferences("edx-health", MODE_PRIVATE);
        web = new WebView(this);
        web.setBackgroundColor(0xFF160C12);
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);          // the page keeps its queue and settings in localStorage
        settings.setAllowFileAccess(true);            // for the page's own files in the APK
        settings.setAllowContentAccess(false);
        web.addJavascriptInterface(new Bridge(), "EdxNative");
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                if (uri.toString().startsWith("file:///android_asset/")) return false;
                // anything else (a link in the page) opens in the browser, never in here
                if ("http".equals(uri.getScheme()) || "https".equals(uri.getScheme())) {
                    try {
                        startActivity(new Intent(Intent.ACTION_VIEW, uri));
                    } catch (RuntimeException ignored) {
                        // no browser to open it with
                    }
                }
                return true;
            }
        });
        setContentView(web);
        if (saved == null) web.loadUrl(PAGE);
        else web.restoreState(saved);
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        web.saveState(out);
    }

    @Override
    public void onBackPressed() {
        if (web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }

    @Override
    protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request != PICK_FOLDER) return;
        boolean ok = false;
        if (result == RESULT_OK && data != null && data.getData() != null) {
            Uri tree = data.getData();
            try {
                getContentResolver().takePersistableUriPermission(tree,
                        Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
                // bring along what was kept privately so far; copying a journal twice is harmless (ids count once)
                for (Map.Entry<String, String> e : readPrivate().entrySet()) appendToTree(tree, e.getKey(), e.getValue());
                prefs.edit().putString(PREF_TREE, tree.toString()).apply();
                ok = true;
            } catch (RuntimeException | IOException e) {
                ok = false;
            }
        }
        call("window.edxNativeFolder && window.edxNativeFolder(" + ok + ")");
    }

    private void call(final String script) {
        runOnUiThread(() -> web.evaluateJavascript(script, null));
    }

    // ---- journals ------------------------------------------------------------------------------------------------

    private static boolean isJournal(String name) {
        return name != null && name.startsWith("journal_") && name.endsWith(".jsonl");
    }

    private static String cleanName(String text) {
        String cleaned = text == null ? "" : text.trim().replaceAll("[^A-Za-z0-9_-]", "_");
        return cleaned.isEmpty() ? "Phone" : cleaned;
    }

    private File privateDir() {
        File base = getExternalFilesDir(null);
        File dir = new File(base != null ? base : getFilesDir(), "sync");
        //noinspection ResultOfMethodCallIgnored
        dir.mkdirs();
        return dir;
    }

    private Uri tree() {
        String saved = prefs.getString(PREF_TREE, null);
        return saved == null ? null : Uri.parse(saved);
    }

    private static String readAll(InputStream in) throws IOException {
        try (InputStream stream = in) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buffer = new byte[16384];
            int n;
            while ((n = stream.read(buffer)) > 0) {
                out.write(buffer, 0, n);
                if (out.size() > MAX_REPLY) throw new IOException("too big");
            }
            return out.toString("UTF-8");
        }
    }

    private Map<String, String> readPrivate() {
        Map<String, String> found = new LinkedHashMap<>();
        File[] files = privateDir().listFiles();
        if (files == null) return found;
        java.util.Arrays.sort(files);
        for (File f : files) {
            if (!f.isFile() || !isJournal(f.getName())) continue;
            try {
                found.put(f.getName(), readAll(new FileInputStream(f)));
            } catch (IOException ignored) {
                // an unreadable journal is skipped, like a junk line
            }
        }
        return found;
    }

    /** Name to document uri for every journal in the chosen folder. */
    private Map<String, Uri> treeJournals(Uri tree) {
        Map<String, Uri> found = new java.util.TreeMap<>();
        Uri children = DocumentsContract.buildChildDocumentsUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree));
        String[] columns = {DocumentsContract.Document.COLUMN_DOCUMENT_ID, DocumentsContract.Document.COLUMN_DISPLAY_NAME};
        try (Cursor c = getContentResolver().query(children, columns, null, null, null)) {
            while (c != null && c.moveToNext()) {
                String name = c.getString(1);
                if (isJournal(name)) found.put(name, DocumentsContract.buildDocumentUriUsingTree(tree, c.getString(0)));
            }
        }
        return found;
    }

    private void appendToTree(Uri tree, String name, String text) throws IOException {
        Uri doc = treeJournals(tree).get(name);
        if (doc == null) {
            Uri parent = DocumentsContract.buildDocumentUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree));
            doc = DocumentsContract.createDocument(getContentResolver(), parent, "application/octet-stream", name);
            if (doc == null) throw new IOException("the folder wouldn't take a new file");
        }
        try (OutputStream out = getContentResolver().openOutputStream(doc, "wa")) {
            if (out == null) throw new IOException("the file couldn't be opened");
            out.write(text.getBytes(StandardCharsets.UTF_8));
        }
    }

    // ---- what the page can ask for -------------------------------------------------------------------------------

    private final class Bridge {

        @JavascriptInterface
        public String edition() {
            return BuildConfig.EDITION;
        }

        @JavascriptInterface
        public String deviceName() {
            return cleanName(Build.MODEL);
        }

        /** One request to the hub, answered later through window.edxNativeReply(id, status, text); status 0: unreachable. */
        @JavascriptInterface
        public void request(final String id, final String method, final String url, final String token, final String body) {
            new Thread(() -> {
                int status = 0;
                String text = "";
                HttpURLConnection conn = null;
                try {
                    URL target = new URL(url);
                    if (!"http".equals(target.getProtocol()) && !"https".equals(target.getProtocol())) throw new IOException("not http");
                    conn = (HttpURLConnection) target.openConnection();
                    conn.setConnectTimeout(6000);
                    conn.setReadTimeout(20000);
                    conn.setInstanceFollowRedirects(false);
                    conn.setRequestMethod("POST".equals(method) ? "POST" : "GET");
                    if (token != null && !token.isEmpty()) conn.setRequestProperty("Authorization", "Bearer " + token);
                    if ("POST".equals(method)) {
                        byte[] bytes = (body == null ? "" : body).getBytes(StandardCharsets.UTF_8);
                        conn.setRequestProperty("Content-Type", "application/json");
                        conn.setDoOutput(true);
                        conn.setFixedLengthStreamingMode(bytes.length);
                        try (OutputStream out = conn.getOutputStream()) {
                            out.write(bytes);
                        }
                    }
                    status = conn.getResponseCode();
                    InputStream in = status >= 400 ? conn.getErrorStream() : conn.getInputStream();
                    text = in == null ? "" : readAll(in);
                } catch (IOException | RuntimeException e) {
                    status = 0;
                    text = "";
                } finally {
                    if (conn != null) conn.disconnect();
                }
                call("window.edxNativeReply(" + JSONObject.quote(id) + "," + status + "," + JSONObject.quote(text) + ")");
            }, "edx-hub").start();
        }

        /** The text of every journal_*.jsonl on this phone, one after another. */
        @JavascriptInterface
        public String readJournals() {
            StringBuilder all = new StringBuilder();
            Uri tree = tree();
            if (tree != null) {
                try {
                    for (Uri doc : treeJournals(tree).values()) {
                        try {
                            InputStream in = getContentResolver().openInputStream(doc);
                            if (in != null) all.append(readAll(in)).append('\n');
                        } catch (IOException | RuntimeException ignored) {
                            // one unreadable journal doesn't hide the others
                        }
                    }
                    return all.toString();
                } catch (RuntimeException e) {
                    // the folder went away (moved, or permission taken back): fall back to the private one
                }
            }
            for (String text : readPrivate().values()) all.append(text).append('\n');
            return all.toString();
        }

        /** Adds lines to the end of journal_&lt;name&gt;.jsonl. False when nothing could be written. */
        @JavascriptInterface
        public boolean append(String name, String text) {
            String file = "journal_" + cleanName(name) + ".jsonl";
            Uri tree = tree();
            if (tree != null) {
                try {
                    appendToTree(tree, file, text);
                    return true;
                } catch (IOException | RuntimeException e) {
                    // fall through: better kept privately than lost
                }
            }
            try (FileOutputStream out = new FileOutputStream(new File(privateDir(), file), true)) {
                out.write(text.getBytes(StandardCharsets.UTF_8));
                return true;
            } catch (IOException e) {
                return false;
            }
        }

        @JavascriptInterface
        public String folderLabel() {
            Uri tree = tree();
            if (tree == null) return "this app's own storage";
            String id = DocumentsContract.getTreeDocumentId(tree);
            int colon = id.indexOf(':');
            return colon >= 0 && colon < id.length() - 1 ? id.substring(colon + 1) : id;
        }

        /** Asks the user for a folder to keep journals in; the answer arrives at window.edxNativeFolder(ok). */
        @JavascriptInterface
        public void chooseFolder() {
            runOnUiThread(() -> {
                try {
                    Intent pick = new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
                    pick.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION
                            | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
                    startActivityForResult(pick, PICK_FOLDER);
                } catch (RuntimeException e) {
                    call("window.edxNativeFolder && window.edxNativeFolder(false)");
                }
            });
        }

        /** Goes back to this app's own storage. What's in the chosen folder stays there. */
        @JavascriptInterface
        public void useAppFolder() {
            prefs.edit().remove(PREF_TREE).apply();
        }
    }
}
