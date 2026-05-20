package uz.soqit.app;

import android.content.Intent;
import android.os.Bundle;
import android.view.View;
import android.widget.PopupMenu;
import android.widget.TextView;
import android.widget.Toast;
import androidx.annotation.NonNull;
import androidx.appcompat.app.AppCompatActivity;
import com.google.android.material.button.MaterialButton;
import com.google.gson.JsonObject;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.Response;
import uz.soqit.app.api.Api;
import uz.soqit.app.api.Endpoints;
import uz.soqit.app.model.ItemsResp;
import uz.soqit.app.model.User;
import uz.soqit.app.util.DateTime;
import uz.soqit.app.util.Prefs;
import uz.soqit.app.util.ReportBlockHelper;

import java.io.IOException;

public class UserProfileActivity extends AppCompatActivity {

    public static final String EXTRA_USER_ID   = "user_id";
    public static final String EXTRA_USER_NAME = "user_name";

    private TextView tvName, tvCity, tvJoined, tvListingsCount, tvRating, tvJob, tvBio;
    private View extraCard;
    private MaterialButton btnChat;

    private long userId;
    private String fallbackName;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_user_profile);

        userId = getIntent().getLongExtra(EXTRA_USER_ID, -1L);
        fallbackName = getIntent().getStringExtra(EXTRA_USER_NAME);
        if (userId <= 0) { finish(); return; }

        tvName = findViewById(R.id.tv_name);
        tvCity = findViewById(R.id.tv_city);
        tvJoined = findViewById(R.id.tv_joined);
        tvListingsCount = findViewById(R.id.tv_listings_count);
        tvRating = findViewById(R.id.tv_rating);
        tvJob = findViewById(R.id.tv_job);
        tvBio = findViewById(R.id.tv_bio);
        extraCard = findViewById(R.id.extra_card);
        btnChat = findViewById(R.id.btn_chat);

        findViewById(R.id.btn_back).setOnClickListener(v -> finish());
        btnChat.setOnClickListener(v -> openChat());

        View btnMore = findViewById(R.id.btn_more);
        if (btnMore != null) {
            // O'z profilini ko'rishda menu kerak emas
            if (Prefs.isLoggedIn(this) && Prefs.getUserId(this) == userId) {
                btnMore.setVisibility(View.GONE);
            } else {
                btnMore.setOnClickListener(v -> showReportBlockMenu(v));
            }
        }

        if (fallbackName != null) tvName.setText(fallbackName);
        tvCity.setText("📍 …");

        // Hozirgi userning o'z profili emasligini tasdiqlash uchun chat tugmani ko'rsatish
        if (Prefs.isLoggedIn(this) && Prefs.getUserId(this) != userId) {
            btnChat.setVisibility(View.VISIBLE);
        }

        fetchUser();
        fetchListingsCount();
    }

    private void fetchUser() {
        Api.client().newCall(Api.get(Endpoints.user(userId))).enqueue(new Callback() {
            @Override public void onFailure(@NonNull Call call, @NonNull IOException e) {
                runOnUiThread(() -> Toast.makeText(UserProfileActivity.this,
                        R.string.error_network, Toast.LENGTH_SHORT).show());
            }
            @Override public void onResponse(@NonNull Call call, @NonNull Response resp) {
                String s; try { s = resp.body() != null ? resp.body().string() : ""; }
                catch (IOException e) { s = ""; }
                final String body = s;
                runOnUiThread(() -> handleUser(body));
            }
        });
    }

    private void handleUser(String body) {
        JsonObject o = null;
        try { o = Api.gson().fromJson(body, JsonObject.class); } catch (Exception ignore) {}
        if (o == null || !o.has("ok") || !o.get("ok").getAsBoolean() || !o.has("user")) return;
        User u = Api.gson().fromJson(o.get("user"), User.class);
        if (u == null) return;

        tvName.setText(u.name == null ? "" : u.name);
        tvCity.setText("📍 " + (u.city == null || u.city.isEmpty() ? getString(R.string.unknown_city) : u.city));
        if (u.created != null && !u.created.isEmpty()) {
            tvJoined.setText(getString(R.string.user_profile_joined,
                    DateTime.relative(this, u.created)));
        }
        if (u.rating > 0) {
            tvRating.setText(String.format("⭐ %.1f", u.rating));
        }

        boolean hasJob = u.job != null && !u.job.trim().isEmpty();
        boolean hasBio = u.bio != null && !u.bio.trim().isEmpty();
        if (hasJob) {
            tvJob.setText("💼 " + u.job);
            tvJob.setVisibility(View.VISIBLE);
        }
        if (hasBio) {
            tvBio.setText(u.bio);
            tvBio.setVisibility(View.VISIBLE);
        }
        extraCard.setVisibility((hasJob || hasBio) ? View.VISIBLE : View.GONE);
    }

    private void fetchListingsCount() {
        Api.client().newCall(Api.get(Endpoints.userItems(userId))).enqueue(new Callback() {
            @Override public void onFailure(@NonNull Call call, @NonNull IOException e) {}
            @Override public void onResponse(@NonNull Call call, @NonNull Response resp) {
                String s; try { s = resp.body() != null ? resp.body().string() : ""; }
                catch (IOException e) { s = ""; }
                final String body = s;
                runOnUiThread(() -> {
                    try {
                        ItemsResp r = Api.gson().fromJson(body, ItemsResp.class);
                        int n = (r != null && r.items != null) ? r.items.size() : 0;
                        tvListingsCount.setText(String.valueOf(n));
                    } catch (Exception ignore) {}
                });
            }
        });
    }

    private void showReportBlockMenu(View anchor) {
        PopupMenu p = new PopupMenu(this, anchor);
        p.getMenuInflater().inflate(R.menu.menu_report_block, p.getMenu());
        p.setOnMenuItemClickListener(item -> {
            int id = item.getItemId();
            if (id == R.id.menu_report) {
                ReportBlockHelper.showReportDialog(this, ReportBlockHelper.TARGET_USER, userId);
                return true;
            } else if (id == R.id.menu_block) {
                ReportBlockHelper.showBlockDialog(this, userId, tvName.getText().toString());
                return true;
            }
            return false;
        });
        p.show();
    }

    private void openChat() {
        if (!Prefs.isLoggedIn(this)) {
            startActivity(new Intent(this, LoginActivity.class));
            return;
        }
        Intent i = new Intent(this, ChatActivity.class);
        i.putExtra(ChatActivity.EXTRA_PARTNER_ID, userId);
        i.putExtra(ChatActivity.EXTRA_PARTNER_NAME, tvName.getText().toString());
        startActivity(i);
    }
}
