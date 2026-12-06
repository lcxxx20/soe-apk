package org.china.soe.soerecruit;

import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.database.sqlite.SQLiteOpenHelper;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Locale;

public class RecruitmentDatabase extends SQLiteOpenHelper {

    private static final String DB_NAME = "soe_recruitment.db";
    private static final int DB_VERSION = 1;

    private static final String[] SHAANXI_TERMS = {
            "陕西", "西安", "宝鸡", "榆林", "延安", "咸阳", "渭南", "汉中", "安康", "商洛", "铜川", "杨凌", "神木",
            "陕", "延长", "长庆", "西电", "长安", "秦", "宝钛", "西凤", "榆能", "延能", "法士特"
    };

    public RecruitmentDatabase(Context context) {
        super(context.getApplicationContext(), DB_NAME, null, DB_VERSION);
    }

    @Override
    public void onCreate(SQLiteDatabase db) {
        db.execSQL(
                "CREATE TABLE IF NOT EXISTS announcements (" +
                        "id INTEGER PRIMARY KEY AUTOINCREMENT," +
                        "source TEXT NOT NULL," +
                        "company TEXT NOT NULL," +
                        "title TEXT NOT NULL," +
                        "publish_date TEXT NOT NULL," +
                        "region TEXT DEFAULT ''," +
                        "detail_url TEXT UNIQUE NOT NULL," +
                        "summary TEXT DEFAULT ''," +
                        "fetched_at TEXT NOT NULL)"
        );
        db.execSQL("CREATE INDEX IF NOT EXISTS idx_publish_date ON announcements(publish_date DESC, id DESC)");
        db.execSQL(
                "CREATE TABLE IF NOT EXISTS custom_sites (" +
                        "id INTEGER PRIMARY KEY AUTOINCREMENT," +
                        "company TEXT NOT NULL," +
                        "region TEXT DEFAULT '全国'," +
                        "url TEXT UNIQUE NOT NULL," +
                        "enabled INTEGER DEFAULT 1)"
        );
        db.execSQL(
                "CREATE TABLE IF NOT EXISTS company_reviews (" +
                        "id INTEGER PRIMARY KEY AUTOINCREMENT," +
                        "company_key TEXT UNIQUE NOT NULL," +
                        "company_name TEXT NOT NULL," +
                        "region TEXT DEFAULT '陕西'," +
                        "tags TEXT DEFAULT ''," +
                        "official_media_review TEXT DEFAULT ''," +
                        "salary_and_benefits TEXT DEFAULT ''," +
                        "folk_and_employee_review TEXT DEFAULT ''," +
                        "live_web_snippets TEXT DEFAULT ''," +
                        "updated_at TEXT NOT NULL)"
        );
    }

    @Override
    public void onUpgrade(SQLiteDatabase db, int oldVersion, int newVersion) {
        onCreate(db);
    }

    private String nowDateTime() {
        return new SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.CHINA).format(new Date());
    }

    private String readAsset(Context context, String fileName) {
        StringBuilder sb = new StringBuilder();
        try (InputStream is = context.getAssets().open(fileName);
             BufferedReader br = new BufferedReader(new InputStreamReader(is, StandardCharsets.UTF_8))) {
            String line;
            while ((line = br.readLine()) != null) {
                sb.append(line).append('\n');
            }
        } catch (Exception ignored) {
        }
        return sb.toString();
    }

    public synchronized void seedDefaultsFromAssets(Context context) {
        SQLiteDatabase db = getWritableDatabase();
        String nowStr = nowDateTime();
        db.beginTransaction();
        try {
            String sitesJson = readAsset(context, "default_sites.json");
            if (!sitesJson.isEmpty()) {
                JSONArray arr = new JSONArray(sitesJson);
                for (int i = 0; i < arr.length(); i++) {
                    JSONObject obj = arr.getJSONObject(i);
                    db.execSQL(
                            "INSERT OR REPLACE INTO custom_sites (company, region, url, enabled) VALUES (?, ?, ?, 1)",
                            new Object[]{
                                    obj.optString("company"),
                                    obj.optString("region", "陕西"),
                                    obj.optString("url")
                            }
                    );
                }
            }

            String reviewsJson = readAsset(context, "default_reviews.json");
            if (!reviewsJson.isEmpty()) {
                JSONArray arr = new JSONArray(reviewsJson);
                for (int i = 0; i < arr.length(); i++) {
                    JSONObject obj = arr.getJSONObject(i);
                    db.execSQL(
                            "INSERT INTO company_reviews (" +
                                    "company_key, company_name, region, tags," +
                                    "official_media_review, salary_and_benefits," +
                                    "folk_and_employee_review, live_web_snippets, updated_at" +
                                    ") VALUES (?, ?, ?, ?, ?, ?, ?, '', ?) " +
                                    "ON CONFLICT(company_key) DO UPDATE SET " +
                                    "company_name = excluded.company_name, " +
                                    "region = excluded.region, " +
                                    "tags = excluded.tags, " +
                                    "official_media_review = excluded.official_media_review, " +
                                    "salary_and_benefits = excluded.salary_and_benefits, " +
                                    "folk_and_employee_review = CASE " +
                                    "WHEN length(company_reviews.folk_and_employee_review) > length(excluded.folk_and_employee_review) " +
                                    "THEN company_reviews.folk_and_employee_review ELSE excluded.folk_and_employee_review END",
                            new Object[]{
                                    obj.optString("company_key"),
                                    obj.optString("company_name"),
                                    obj.optString("region", "陕西"),
                                    obj.optString("tags"),
                                    obj.optString("official_media_review"),
                                    obj.optString("salary_and_benefits"),
                                    obj.optString("folk_and_employee_review"),
                                    nowStr
                            }
                    );
                }
            }
            db.setTransactionSuccessful();
        } catch (Exception ignored) {
        } finally {
            db.endTransaction();
        }
    }

    public synchronized boolean addOfficialSite(String company, String url, String region) {
        String c = company == null ? "" : company.trim();
        String u = url == null ? "" : url.trim();
        String r = region == null || region.trim().isEmpty() ? "陕西" : region.trim();
        if (c.isEmpty() || !u.startsWith("http")) {
            return false;
        }
        SQLiteDatabase db = getWritableDatabase();
        db.execSQL(
                "INSERT OR REPLACE INTO custom_sites (company, region, url, enabled) VALUES (?, ?, ?, 1)",
                new Object[]{c, r, u}
        );
        return true;
    }

    public synchronized List<Models.SiteInfo> getEnabledOfficialSites() {
        List<Models.SiteInfo> list = new ArrayList<>();
        SQLiteDatabase db = getReadableDatabase();
        try (Cursor cursor = db.rawQuery("SELECT company, region, url FROM custom_sites WHERE enabled = 1", null)) {
            while (cursor.moveToNext()) {
                list.add(new Models.SiteInfo(
                        cursor.getString(0),
                        cursor.getString(1),
                        cursor.getString(2)
                ));
            }
        }
        return list;
    }

    public synchronized int upsertMany(List<Models.JobAnnouncement> items) {
        if (items == null || items.isEmpty()) {
            return 0;
        }
        int changed = 0;
        SQLiteDatabase db = getWritableDatabase();
        db.beginTransaction();
        try {
            for (Models.JobAnnouncement item : items) {
                ContentValues existing = null;
                boolean exists = false;
                String oldSummary = "";
                try (Cursor c = db.rawQuery(
                        "SELECT summary FROM announcements WHERE detail_url = ? LIMIT 1",
                        new String[]{item.detailUrl})) {
                    if (c.moveToFirst()) {
                        exists = true;
                        oldSummary = c.getString(0) == null ? "" : c.getString(0);
                    }
                }
                ContentValues cv = new ContentValues();
                cv.put("source", item.source);
                cv.put("company", item.company);
                cv.put("title", item.title);
                cv.put("publish_date", item.publishDate);
                cv.put("region", item.region);
                cv.put("detail_url", item.detailUrl);
                cv.put("summary", (item.summary != null && item.summary.length() > oldSummary.length()) ? item.summary : oldSummary);
                cv.put("fetched_at", item.fetchedAt);

                if (exists) {
                    int rows = db.update("announcements", cv, "detail_url = ?", new String[]{item.detailUrl});
                    if (rows > 0) changed++;
                } else {
                    long id = db.insert("announcements", null, cv);
                    if (id > 0) changed++;
                }
            }
            db.setTransactionSuccessful();
        } finally {
            db.endTransaction();
        }
        return changed;
    }

    public synchronized List<Models.JobAnnouncement> search(String keyword, String sourceFilter, int limit) {
        List<String> clauses = new ArrayList<>();
        List<String> params = new ArrayList<>();

        if ("OFFICIAL_ONLY".equals(sourceFilter)) {
            clauses.add("source = '企业官网'");
        } else if ("SHAANXI_ONLY".equals(sourceFilter)) {
            List<String> sub = new ArrayList<>();
            for (String term : SHAANXI_TERMS) {
                sub.add("(region LIKE ? OR company LIKE ? OR title LIKE ?)");
                String kwTerm = "%" + term + "%";
                params.add(kwTerm);
                params.add(kwTerm);
                params.add(kwTerm);
            }
            clauses.add("(" + join(" OR ", sub) + ")");
        }

        if (keyword != null && !keyword.trim().isEmpty()) {
            String[] tokens = keyword.trim().split("\\s+");
            for (String token : tokens) {
                if (token.isEmpty()) continue;
                String kw = "%" + token + "%";
                clauses.add("(title LIKE ? OR company LIKE ? OR region LIKE ? OR summary LIKE ?)");
                params.add(kw);
                params.add(kw);
                params.add(kw);
                params.add(kw);
            }
        }

        String whereSql = clauses.isEmpty() ? "" : ("WHERE " + join(" AND ", clauses));
        String sql = "SELECT source, company, title, publish_date, region, detail_url, summary, fetched_at " +
                "FROM announcements " + whereSql + " ORDER BY publish_date DESC, id DESC LIMIT ?";
        params.add(String.valueOf(limit));

        List<Models.JobAnnouncement> results = new ArrayList<>();
        SQLiteDatabase db = getReadableDatabase();
        try (Cursor c = db.rawQuery(sql, params.toArray(new String[0]))) {
            while (c.moveToNext()) {
                results.add(new Models.JobAnnouncement(
                        c.getString(0),
                        c.getString(1),
                        c.getString(2),
                        c.getString(3),
                        c.getString(4),
                        c.getString(5),
                        c.getString(6),
                        c.getString(7)
                ));
            }
        }
        return results;
    }

    public synchronized List<Models.EnterpriseReview> getAllReviews() {
        return searchReviews("");
    }

    public synchronized Models.EnterpriseReview matchReviewForCompany(String companyOrTitle) {
        if (companyOrTitle == null || companyOrTitle.isEmpty()) {
            return null;
        }
        String prefix = companyOrTitle.length() > 4 ? companyOrTitle.substring(0, 4) : companyOrTitle;
        for (Models.EnterpriseReview rev : getAllReviews()) {
            if (companyOrTitle.contains(rev.companyKey) || rev.companyName.contains(prefix)) {
                return rev;
            }
        }
        return null;
    }

    public synchronized List<Models.EnterpriseReview> searchReviews(String keyword) {
        List<String> clauses = new ArrayList<>();
        List<String> params = new ArrayList<>();
        if (keyword != null && !keyword.trim().isEmpty()) {
            String[] tokens = keyword.trim().split("\\s+");
            for (String token : tokens) {
                if (token.isEmpty()) continue;
                String kw = "%" + token + "%";
                clauses.add("(company_name LIKE ? OR tags LIKE ? OR official_media_review LIKE ? " +
                        "OR salary_and_benefits LIKE ? OR folk_and_employee_review LIKE ? " +
                        "OR live_web_snippets LIKE ? OR region LIKE ?)");
                for (int i = 0; i < 7; i++) {
                    params.add(kw);
                }
            }
        }
        String whereSql = clauses.isEmpty() ? "" : ("WHERE " + join(" AND ", clauses));
        String sql = "SELECT company_key, company_name, region, tags, official_media_review, " +
                "salary_and_benefits, folk_and_employee_review, live_web_snippets, updated_at " +
                "FROM company_reviews " + whereSql + " ORDER BY id ASC";

        List<Models.EnterpriseReview> list = new ArrayList<>();
        SQLiteDatabase db = getReadableDatabase();
        try (Cursor c = db.rawQuery(sql, params.toArray(new String[0]))) {
            while (c.moveToNext()) {
                list.add(new Models.EnterpriseReview(
                        c.getString(0),
                        c.getString(1),
                        c.getString(2),
                        c.getString(3),
                        c.getString(4),
                        c.getString(5),
                        c.getString(6),
                        c.getString(7),
                        c.getString(8)
                ));
            }
        }
        return list;
    }

    public synchronized void updateLiveReviewSnippets(String companyKey, String companyName, String liveText) {
        String key = companyKey == null ? "" : companyKey.trim();
        if (key.isEmpty()) return;
        String nowStr = nowDateTime();
        SQLiteDatabase db = getWritableDatabase();
        db.execSQL(
                "INSERT INTO company_reviews (" +
                        "company_key, company_name, region, tags," +
                        "official_media_review, salary_and_benefits," +
                        "folk_and_employee_review, live_web_snippets, updated_at" +
                        ") VALUES (?, ?, '陕西/全国', '实时联网采集评价', '', '', '', ?, ?) " +
                        "ON CONFLICT(company_key) DO UPDATE SET " +
                        "live_web_snippets = excluded.live_web_snippets, " +
                        "updated_at = excluded.updated_at",
                new Object[]{key, companyName == null ? key : companyName, liveText, nowStr}
        );
    }

    public synchronized boolean appendUserNoteToReview(String companyKey, String companyName, String userComment) {
        String key = companyKey == null ? "" : companyKey.trim();
        String comment = userComment == null ? "" : userComment.trim();
        if (key.isEmpty() || comment.isEmpty()) {
            return false;
        }
        String nowStr = new SimpleDateFormat("yyyy-MM-dd HH:mm", Locale.CHINA).format(new Date());
        String noteLine = "\n[用户本地记录 " + nowStr + "]：" + comment;
        String name = (companyName == null || companyName.trim().isEmpty()) ? key : companyName.trim();

        SQLiteDatabase db = getWritableDatabase();
        db.execSQL(
                "INSERT INTO company_reviews (" +
                        "company_key, company_name, region, tags," +
                        "official_media_review, salary_and_benefits," +
                        "folk_and_employee_review, live_web_snippets, updated_at" +
                        ") VALUES (?, ?, '陕西', '用户自建口碑', '暂无预置官媒记录', '待补充', ?, '', ?) " +
                        "ON CONFLICT(company_key) DO UPDATE SET " +
                        "folk_and_employee_review = company_reviews.folk_and_employee_review || ?, " +
                        "updated_at = ?",
                new Object[]{key, name, noteLine, nowStr, noteLine, nowStr}
        );
        return true;
    }

    private static String join(String delim, List<String> parts) {
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < parts.size(); i++) {
            if (i > 0) sb.append(delim);
            sb.append(parts.get(i));
        }
        return sb.toString();
    }
}
