package org.china.soe.soerecruit;

import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.widget.TextView;

import androidx.annotation.NonNull;
import androidx.recyclerview.widget.RecyclerView;

import java.util.ArrayList;
import java.util.List;

public class ItemAdapter extends RecyclerView.Adapter<RecyclerView.ViewHolder> {

    public interface OnJobClickListener {
        void onJobClick(Models.JobAnnouncement job);
    }

    public interface OnReviewClickListener {
        void onReviewClick(Models.EnterpriseReview review);
    }

    private static final int TYPE_JOB = 0;
    private static final int TYPE_REVIEW = 1;

    private boolean reviewMode = false;
    private List<Models.JobAnnouncement> jobs = new ArrayList<>();
    private List<Models.EnterpriseReview> reviews = new ArrayList<>();
    private List<Models.EnterpriseReview> cachedAllReviews = new ArrayList<>();

    private final OnJobClickListener jobClickListener;
    private final OnReviewClickListener reviewClickListener;

    public ItemAdapter(OnJobClickListener jobClickListener, OnReviewClickListener reviewClickListener) {
        this.jobClickListener = jobClickListener;
        this.reviewClickListener = reviewClickListener;
    }

    public void setJobs(List<Models.JobAnnouncement> jobs, List<Models.EnterpriseReview> allReviews) {
        this.reviewMode = false;
        this.jobs = jobs != null ? jobs : new ArrayList<>();
        this.cachedAllReviews = allReviews != null ? allReviews : new ArrayList<>();
        notifyDataSetChanged();
    }

    public void setReviews(List<Models.EnterpriseReview> reviews) {
        this.reviewMode = true;
        this.reviews = reviews != null ? reviews : new ArrayList<>();
        notifyDataSetChanged();
    }

    @Override
    public int getItemViewType(int position) {
        return reviewMode ? TYPE_REVIEW : TYPE_JOB;
    }

    @Override
    public int getItemCount() {
        return reviewMode ? reviews.size() : jobs.size();
    }

    @NonNull
    @Override
    public RecyclerView.ViewHolder onCreateViewHolder(@NonNull ViewGroup parent, int viewType) {
        LayoutInflater inflater = LayoutInflater.from(parent.getContext());
        if (viewType == TYPE_REVIEW) {
            View v = inflater.inflate(R.layout.item_review_card, parent, false);
            return new ReviewHolder(v);
        }
        View v = inflater.inflate(R.layout.item_job_card, parent, false);
        return new JobHolder(v);
    }

    @Override
    public void onBindViewHolder(@NonNull RecyclerView.ViewHolder holder, int position) {
        if (holder instanceof JobHolder) {
            Models.JobAnnouncement item = jobs.get(position);
            JobHolder h = (JobHolder) holder;
            h.tvDate.setText(item.publishDate);
            h.tvSource.setText("企业官网".equals(item.source) ? "★ 官网直连" : item.source);
            h.tvRegion.setText(item.region == null || item.region.isEmpty() ? "全国" : item.region);
            h.tvTitle.setText(item.title);
            h.tvCompany.setText(item.company);
            h.tvHasReview.setVisibility(hasMatchedReview(item.company + " " + item.title) ? View.VISIBLE : View.GONE);
            h.itemView.setOnClickListener(v -> jobClickListener.onJobClick(item));
        } else if (holder instanceof ReviewHolder) {
            Models.EnterpriseReview rev = reviews.get(position);
            ReviewHolder h = (ReviewHolder) holder;
            h.tvName.setText(rev.companyName);
            h.tvRegion.setText(rev.region);
            h.tvTags.setText("标签：" + rev.tags);
            String preview = rev.salaryAndBenefits != null && !rev.salaryAndBenefits.isEmpty()
                    ? rev.salaryAndBenefits : rev.folkAndEmployeeReview;
            h.tvPreview.setText(preview);
            h.itemView.setOnClickListener(v -> reviewClickListener.onReviewClick(rev));
        }
    }

    private boolean hasMatchedReview(String text) {
        if (text == null || text.isEmpty()) return false;
        String prefix = text.length() > 4 ? text.substring(0, 4) : text;
        for (Models.EnterpriseReview rev : cachedAllReviews) {
            if (text.contains(rev.companyKey) || rev.companyName.contains(prefix)) {
                return true;
            }
        }
        return false;
    }

    static class JobHolder extends RecyclerView.ViewHolder {
        final TextView tvDate, tvSource, tvRegion, tvHasReview, tvTitle, tvCompany;

        JobHolder(@NonNull View itemView) {
            super(itemView);
            tvDate = itemView.findViewById(R.id.tvJobDate);
            tvSource = itemView.findViewById(R.id.tvJobSource);
            tvRegion = itemView.findViewById(R.id.tvJobRegion);
            tvHasReview = itemView.findViewById(R.id.tvJobHasReview);
            tvTitle = itemView.findViewById(R.id.tvJobTitle);
            tvCompany = itemView.findViewById(R.id.tvJobCompany);
        }
    }

    static class ReviewHolder extends RecyclerView.ViewHolder {
        final TextView tvName, tvRegion, tvTags, tvPreview;

        ReviewHolder(@NonNull View itemView) {
            super(itemView);
            tvName = itemView.findViewById(R.id.tvReviewName);
            tvRegion = itemView.findViewById(R.id.tvReviewRegion);
            tvTags = itemView.findViewById(R.id.tvReviewTags);
            tvPreview = itemView.findViewById(R.id.tvReviewPreview);
        }
    }
}
