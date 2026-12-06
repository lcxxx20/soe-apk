package org.china.soe.soerecruit;

import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.KeyEvent;
import android.view.LayoutInflater;
import android.view.View;
import android.view.inputmethod.EditorInfo;
import android.widget.EditText;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import androidx.appcompat.app.AlertDialog;
import androidx.appcompat.app.AppCompatActivity;
import androidx.recyclerview.widget.LinearLayoutManager;
import androidx.recyclerview.widget.RecyclerView;
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout;

import com.google.android.material.button.MaterialButton;
import com.google.android.material.dialog.MaterialAlertDialogBuilder;

import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;

public class MainActivity extends AppCompatActivity {

    private RecruitmentDatabase db;
    private SOERecruitmentScraper scraper;
    private final ExecutorService bgExecutor = Executors.newCachedThreadPool();
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private final AtomicBoolean syncing = new AtomicBoolean(false);

    private EditText etSearch;
    private MaterialButton btnMode, btnFilter, btnSync;
    private TextView tvStatus, tvEmpty;
    private SwipeRefreshLayout swipeRefresh;
    private ItemAdapter adapter;

    private String viewMode = "JOBS";       // JOBS or REVIEWS
    private String sourceFilter = "ALL";    // ALL / SHAANXI_ONLY / OFFICIAL_ONLY

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);

        db = new RecruitmentDatabase(this);
        scraper = new SOERecruitmentScraper(10, 8);

        etSearch = findViewById(R.id.etSearch);
        btnMode = findViewById(R.id.btnMode);
        btnFilter = findViewById(R.id.btnFilter);
        btnSync = findViewById(R.id.btnSync);
        tvStatus = findViewById(R.id.tvStatus);
        tvEmpty = findViewById(R.id.tvEmpty);
        swipeRefresh = findViewById(R.id.swipeRefresh);
        RecyclerView recyclerView = findViewById(R.id.recyclerView);

        adapter = new ItemAdapter(this::showJobDetailDialog, this::showReviewDetailDialog);
        recyclerView.setLayoutManager(new LinearLayoutManager(this));
        recyclerView.setAdapter(adapter);

        findViewById(R.id.btnSearch).setOnClickListener(v -> refreshCurrentView());
        btnSync.setOnClickListener(v -> triggerOnlineSync());
        btnMode.setOnClickListener(v -> toggleViewMode());
        btnFilter.setOnClickListener(v -> toggleSourceFilter());
        findViewById(R.id.btnAdd).setOnClickListener(v -> openCustomActionDialog());

        etSearch.setOnEditorActionListener((v, actionId, event) -> {
            if (actionId == EditorInfo.IME_ACTION_SEARCH ||
                    (event != null && event.getKeyCode() == KeyEvent.KEYCODE_ENTER && event.getAction() == KeyEvent.ACTION_DOWN)) {
                refreshCurrentView();
                return true;
            }
            return false;
        });

        swipeRefresh.setOnRefreshListener(this::triggerOnlineSync);

        tvStatus.setText("正在初始化本地央国企官网与口碑档案...");
        bgExecutor.execute(() -> {
            db.seedDefaultsFromAssets(MainActivity.this);
            mainHandler.post(() -> {
                refreshCurrentView();
                triggerOnlineSync();
            });
        });
    }

    @Override
    protected void onDestroy() {
        super.onDestroy();
        bgExecutor.shutdownNow();
    }

    private void toggleViewMode() {
        if ("JOBS".equals(viewMode)) {
            viewMode = "REVIEWS";
            btnMode.setText("最新招聘公告");
            tvStatus.setText("当前模式：央国企多维评价库（官媒评级 + 薪酬披露 + 员工口碑）");
        } else {
            viewMode = "JOBS";
            btnMode.setText("企业口碑评价库");
            tvStatus.setText("当前模式：最新招聘公告列表（按发布时间倒序）");
        }
        refreshCurrentView();
    }

    private void toggleSourceFilter() {
        if ("ALL".equals(sourceFilter)) {
            sourceFilter = "SHAANXI_ONLY";
            btnFilter.setText("筛选: 仅陕西省市");
        } else if ("SHAANXI_ONLY".equals(sourceFilter)) {
            sourceFilter = "OFFICIAL_ONLY";
            btnFilter.setText("筛选: 仅官网直连");
        } else {
            sourceFilter = "ALL";
            btnFilter.setText("筛选: 全部央国企");
        }
        refreshCurrentView();
    }

    private void refreshCurrentView() {
        String kw = etSearch.getText().toString().trim();
        bgExecutor.execute(() -> {
            if ("REVIEWS".equals(viewMode)) {
                List<Models.EnterpriseReview> reviews = db.searchReviews(kw);
                mainHandler.post(() -> {
                    adapter.setReviews(reviews);
                    tvEmpty.setText("未找到匹配的企业口碑档案，可点击【+官网/点评】或搜索其他关键词");
                    tvEmpty.setVisibility(reviews.isEmpty() ? View.VISIBLE : View.GONE);
                });
            } else {
                List<Models.JobAnnouncement> records = db.search(kw, sourceFilter, 180);
                List<Models.EnterpriseReview> allReviews = db.getAllReviews();
                mainHandler.post(() -> {
                    adapter.setJobs(records, allReviews);
                    tvEmpty.setText("暂无匹配的国企招聘公告，请点击【直连刷新】或更换关键字");
                    tvEmpty.setVisibility(records.isEmpty() ? View.VISIBLE : View.GONE);
                });
            }
        });
    }

    private void triggerOnlineSync() {
        if (!syncing.compareAndSet(false, true)) {
            Toast.makeText(this, "正在同步中，请稍候...", Toast.LENGTH_SHORT).show();
            swipeRefresh.setRefreshing(false);
            return;
        }
        btnSync.setEnabled(false);
        swipeRefresh.setRefreshing(true);

        bgExecutor.execute(() -> {
            List<Models.SiteInfo> sites = db.getEnabledOfficialSites();
            mainHandler.post(() -> tvStatus.setText("手机正在并发直连 " + sites.size() + " 家陕西及全国央国企官网..."));

            List<Models.JobAnnouncement> items = scraper.syncAllSources(sites, (done, total, name, count) ->
                    mainHandler.post(() -> tvStatus.setText(
                            String.format(Locale.CHINA, "直连同步中 [%d/%d] %s | 已抓取 %d 条", done, total, name, count)
                    ))
            );
            int added = db.upsertMany(items);
            String timeStr = new SimpleDateFormat("HH:mm:ss", Locale.CHINA).format(new Date());

            mainHandler.post(() -> {
                syncing.set(false);
                btnSync.setEnabled(true);
                swipeRefresh.setRefreshing(false);
                tvStatus.setText(String.format(
                        Locale.CHINA, "最后同步 %s | 获取 %d 条公告 (新增/更新 %d 条)", timeStr, items.size(), added
                ));
                refreshCurrentView();
            });
        });
    }

    private void showJobDetailDialog(Models.JobAnnouncement item) {
        TextView tvContent = createDialogBodyTextView();
        ScrollView scrollView = wrapInScrollView(tvContent);

        Models.EnterpriseReview matchedRev = db.matchReviewForCompany(item.company + " " + item.title);
        String revPreview = matchedRev != null
                ? ("\n\n====================================\n" + Models.formatReviewBlock(matchedRev))
                : ("\n\n[提示] 点击下方【联网深搜评价】可实时抓取全网对 " + item.company + " 的官媒与员工评价。");

        tvContent.setText("正在从 " + item.company + " 官网加载招聘正文...\n\n" + item.summary + revPreview);

        AlertDialog dialog = new MaterialAlertDialogBuilder(this)
                .setTitle(item.company + " (" + item.source + ")")
                .setView(scrollView)
                .setPositiveButton("打开官网原网页", null)
                .setNeutralButton("联网深搜评价", null)
                .setNegativeButton("关闭", null)
                .create();

        dialog.setOnShowListener(d -> {
            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> openExternalUrl(item.detailUrl));
            dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener(v -> {
                tvContent.append("\n\n>>> 正在实时联网检索各平台对【" + item.company + "】的评价...");
                bgExecutor.execute(() -> {
                    String liveTxt = scraper.fetchLiveCompanyReviews(item.company);
                    String key = item.company.length() > 6 ? item.company.substring(0, 6) : item.company;
                    db.updateLiveReviewSnippets(key, item.company, liveTxt);
                    String block = "\n\n--- 全网实时深搜评价 (" + item.company + ") ---\n" + liveTxt;
                    mainHandler.post(() -> tvContent.append(block));
                });
            });
        });
        dialog.show();

        bgExecutor.execute(() -> {
            Models.DetailResult detail = scraper.fetchAnnouncementDetail(item.detailUrl);
            StringBuilder linksText = new StringBuilder();
            if (!detail.applyLinks.isEmpty()) {
                linksText.append("\n\n--- 正文内嵌官网报名/附件链接 ---\n");
                for (String lk : detail.applyLinks) {
                    linksText.append(lk).append('\n');
                }
            }
            String fullText = "【公告标题】" + item.title + "\n" +
                    "【招聘企业】" + item.company + " | 【渠道】" + item.source + "\n" +
                    "【发布时间】" + item.publishDate + " | 【地区】" + item.region + "\n" +
                    "【官网链接】" + item.detailUrl + "\n\n" +
                    "--- 招聘公告详情 ---\n" + detail.bodyText + linksText + revPreview;
            mainHandler.post(() -> tvContent.setText(fullText));
        });
    }

    private void showReviewDetailDialog(Models.EnterpriseReview rev) {
        TextView tvContent = createDialogBodyTextView();
        tvContent.setText(Models.formatReviewBlock(rev));
        ScrollView scrollView = wrapInScrollView(tvContent);

        AlertDialog dialog = new MaterialAlertDialogBuilder(this)
                .setTitle("企业口碑档案 - " + rev.companyName)
                .setView(scrollView)
                .setPositiveButton("查看该企招聘", (d, w) -> {
                    viewMode = "JOBS";
                    btnMode.setText("企业口碑评价库");
                    etSearch.setText(rev.companyKey);
                    refreshCurrentView();
                })
                .setNeutralButton("联网深搜最新评价", null)
                .setNegativeButton("关闭", null)
                .create();

        dialog.setOnShowListener(d ->
                dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener(v -> {
                    tvContent.append("\n\n>>> 正在手机端联网检索《" + rev.companyName + "》最新全网评价...");
                    bgExecutor.execute(() -> {
                        String liveTxt = scraper.fetchLiveCompanyReviews(rev.companyName);
                        db.updateLiveReviewSnippets(rev.companyKey, rev.companyName, liveTxt);
                        Models.EnterpriseReview refreshed = db.matchReviewForCompany(rev.companyName);
                        mainHandler.post(() -> {
                            if (refreshed != null) {
                                tvContent.setText(Models.formatReviewBlock(refreshed));
                            } else {
                                tvContent.append("\n\n" + liveTxt);
                            }
                        });
                    });
                })
        );
        dialog.show();
    }

    private void openCustomActionDialog() {
        View view = LayoutInflater.from(this).inflate(R.layout.dialog_custom_action, null);
        EditText etComp = view.findViewById(R.id.etCustomCompany);
        EditText etRegion = view.findViewById(R.id.etCustomRegion);
        EditText etUrl = view.findViewById(R.id.etCustomUrl);
        EditText etNote = view.findViewById(R.id.etCustomNote);

        AlertDialog dialog = new MaterialAlertDialogBuilder(this)
                .setTitle("新增国企官网或追加企业评价")
                .setView(view)
                .setPositiveButton("保存官网并抓取", null)
                .setNeutralButton("保存企业评价笔记", null)
                .setNegativeButton("取消", null)
                .create();

        dialog.setOnShowListener(d -> {
            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
                String comp = etComp.getText().toString();
                String url = etUrl.getText().toString();
                String reg = etRegion.getText().toString();
                bgExecutor.execute(() -> {
                    boolean ok = db.addOfficialSite(comp, url, reg);
                    mainHandler.post(() -> {
                        if (ok) {
                            dialog.dismiss();
                            triggerOnlineSync();
                        } else {
                            Toast.makeText(this, "请填写有效的国企名称与 http/https 网址", Toast.LENGTH_SHORT).show();
                        }
                    });
                });
            });

            dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener(v -> {
                String comp = etComp.getText().toString().trim();
                String note = etNote.getText().toString().trim();
                String key = comp.length() > 6 ? comp.substring(0, 6) : comp;
                bgExecutor.execute(() -> {
                    boolean ok = db.appendUserNoteToReview(key, comp, note);
                    mainHandler.post(() -> {
                        if (ok) {
                            dialog.dismiss();
                            viewMode = "REVIEWS";
                            btnMode.setText("最新招聘公告");
                            tvStatus.setText("已成功为《" + comp + "》追加本地口碑点评");
                            refreshCurrentView();
                        } else {
                            Toast.makeText(this, "请填写国企名称与评价内容", Toast.LENGTH_SHORT).show();
                        }
                    });
                });
            });
        });
        dialog.show();
    }

    private TextView createDialogBodyTextView() {
        TextView tv = new TextView(this);
        int pad = (int) (16 * getResources().getDisplayMetrics().density);
        tv.setPadding(pad, pad / 2, pad, pad / 2);
        tv.setTextSize(14f);
        tv.setLineSpacing(0f, 1.25f);
        tv.setTextIsSelectable(true);
        return tv;
    }

    private ScrollView wrapInScrollView(View child) {
        ScrollView sv = new ScrollView(this);
        sv.addView(child);
        return sv;
    }

    private void openExternalUrl(String url) {
        try {
            Intent intent = new Intent(Intent.ACTION_VIEW, Uri.parse(url));
            startActivity(intent);
        } catch (Exception e) {
            Toast.makeText(this, "无法打开链接：" + e.getMessage(), Toast.LENGTH_SHORT).show();
        }
    }
}
