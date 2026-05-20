package uz.soqit.app;

import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ImageView;
import android.widget.PopupMenu;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.widget.Toast;
import androidx.annotation.NonNull;
import androidx.appcompat.app.AlertDialog;
import androidx.appcompat.app.AppCompatActivity;
import androidx.viewpager2.widget.ViewPager2;
import com.google.android.material.button.MaterialButton;
import com.google.android.material.floatingactionbutton.FloatingActionButton;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.Response;
import uz.soqit.app.adapter.ImageCarouselAdapter;
import uz.soqit.app.api.Api;
import uz.soqit.app.api.Endpoints;
import uz.soqit.app.model.Item;
import uz.soqit.app.model.ItemResp;
import uz.soqit.app.util.DateTime;
import uz.soqit.app.util.Favorites;
import uz.soqit.app.util.InsetsHelper;
import uz.soqit.app.util.Prefs;
import uz.soqit.app.util.ReportBlockHelper;

import java.io.IOException;

public class ItemDetailActivity extends AppCompatActivity {

    public static final String EXTRA_ITEM_ID = "item_id";

    private long itemId;
    private Item currentItem;

    private ProgressBar progress;
    private ViewPager2 imagePager;
    private LinearLayout dotsContainer;
    private TextView tvNoImage;
    private TextView tvTitle, tvCity, tvTime, tvCategory, tvDescription, tvSellerName;
    private ImageView btnFav;
    private MaterialButton btnMessage;
    private FloatingActionButton btnCall;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_item_detail);
        getWindow().setStatusBarColor(0);

        itemId = getIntent().getLongExtra(EXTRA_ITEM_ID, -1L);
        if (itemId <= 0) { finish(); return; }

        bindViews();
        setupClickListeners();
        fetchItem();
    }

    private void bindViews() {
        progress = findViewById(R.id.progress);
        imagePager = findViewById(R.id.image_pager);
        dotsContainer = findViewById(R.id.dots);
        tvNoImage = findViewById(R.id.tv_no_image);
        tvTitle = findViewById(R.id.tv_title);
        tvCity = findViewById(R.id.tv_city);
        tvTime = findViewById(R.id.tv_time);
        tvCategory = findViewById(R.id.tv_category);
        tvDescription = findViewById(R.id.tv_description);
        tvSellerName = findViewById(R.id.tv_seller_name);
        btnFav = findViewById(R.id.btn_fav);
        btnMessage = findViewById(R.id.btn_message);
        btnCall = findViewById(R.id.btn_call);

        InsetsHelper.applyBottomInset(findViewById(R.id.action_bar));
    }

    private void setupClickListeners() {
        findViewById(R.id.btn_back).setOnClickListener(v -> finish());
        findViewById(R.id.btn_share).setOnClickListener(v -> shareItem());
        btnFav.setOnClickListener(v -> toggleFavorite());
        btnMessage.setOnClickListener(v -> onMessageClick());
        btnCall.setOnClickListener(v -> onCallClick());

        View btnMore = findViewById(R.id.btn_more);
        if (btnMore != null) btnMore.setOnClickListener(this::showReportBlockMenu);

        View.OnClickListener openSeller = v -> openSellerProfile();
        View card = findViewById(R.id.card_seller);
        if (card != null) card.setOnClickListener(openSeller);
        tvSellerName.setOnClickListener(openSeller);
        View avatar = findViewById(R.id.iv_seller_avatar);
        if (avatar != null) avatar.setOnClickListener(openSeller);
    }

    private void showReportBlockMenu(View anchor) {
        if (currentItem == null) return;
        // O'z e'lonida menu yashiriladi
        if (Prefs.isLoggedIn(this) && Prefs.getUserId(this) == currentItem.user_id) return;
        PopupMenu p = new PopupMenu(this, anchor);
        p.getMenuInflater().inflate(R.menu.menu_report_block, p.getMenu());
        p.setOnMenuItemClickListener(item -> {
            int id = item.getItemId();
            if (id == R.id.menu_report) {
                ReportBlockHelper.showReportDialog(this, ReportBlockHelper.TARGET_LISTING, currentItem.id);
                return true;
            } else if (id == R.id.menu_block) {
                ReportBlockHelper.showBlockDialog(this, currentItem.user_id,
                        currentItem.user_name == null ? "" : currentItem.user_name);
                return true;
            }
            return false;
        });
        p.show();
    }

    private void openSellerProfile() {
        if (currentItem == null || currentItem.user_id <= 0) return;
        Intent i = new Intent(this, UserProfileActivity.class);
        i.putExtra(UserProfileActivity.EXTRA_USER_ID, currentItem.user_id);
        i.putExtra(UserProfileActivity.EXTRA_USER_NAME,
                currentItem.user_name == null ? "" : currentItem.user_name);
        startActivity(i);
    }

    private void fetchItem() {
        progress.setVisibility(View.VISIBLE);
        StringBuilder url = new StringBuilder(Endpoints.item(itemId));
        if (Prefs.isLoggedIn(this)) {
            url.append("?uid=").append(Prefs.getUserId(this));
        }
        Api.client().newCall(Api.get(url.toString())).enqueue(new Callback() {
            @Override public void onFailure(@NonNull Call call, @NonNull IOException e) {
                runOnUiThread(() -> {
                    progress.setVisibility(View.GONE);
                    Toast.makeText(ItemDetailActivity.this, R.string.error_network, Toast.LENGTH_LONG).show();
                });
            }
            @Override public void onResponse(@NonNull Call call, @NonNull Response resp) {
                String s; try { s = resp.body() != null ? resp.body().string() : ""; }
                catch (IOException e) { s = ""; }
                final String body = s;
                runOnUiThread(() -> {
                    progress.setVisibility(View.GONE);
                    try {
                        ItemResp r = Api.gson().fromJson(body, ItemResp.class);
                        if (r != null && r.ok && r.item != null) {
                            currentItem = r.item;
                            render(r.item);
                        } else {
                            Toast.makeText(ItemDetailActivity.this, R.string.error_unknown, Toast.LENGTH_LONG).show();
                        }
                    } catch (Exception e) {
                        Toast.makeText(ItemDetailActivity.this, R.string.error_unknown, Toast.LENGTH_LONG).show();
                    }
                });
            }
        });
    }

    private void render(@NonNull Item it) {
        // Rasmlar
        boolean hasImages = it.images != null && !it.images.isEmpty();
        if (hasImages) {
            imagePager.setVisibility(View.VISIBLE);
            tvNoImage.setVisibility(View.GONE);
            imagePager.setAdapter(new ImageCarouselAdapter(it.images));
            buildDots(it.images.size());
            imagePager.registerOnPageChangeCallback(new ViewPager2.OnPageChangeCallback() {
                @Override public void onPageSelected(int position) { updateDots(position); }
            });
            updateDots(0);
        } else {
            imagePager.setVisibility(View.GONE);
            tvNoImage.setVisibility(View.VISIBLE);
        }

        tvTitle.setText(it.title);
        tvCity.setText(it.city == null ? "" : "📍 " + it.city);
        tvTime.setText("🕒 " + DateTime.relative(this, it.created));

        // Kategoriya
        String catLabel = it.category != null ? it.category : "";
        tvCategory.setText(catLabel);

        // Tavsif
        if (it.description == null || it.description.trim().isEmpty()) {
            tvDescription.setText(R.string.detail_no_description);
            tvDescription.setTextColor(getColor(R.color.text_tertiary));
        } else {
            tvDescription.setText(it.description);
        }

        // Beruvchi
        tvSellerName.setText(it.user_name == null ? "" : it.user_name);

        // Sevimli holatini ko'rsatish
        updateFavIcon();
    }

    private void buildDots(int count) {
        dotsContainer.removeAllViews();
        if (count <= 1) return;
        float density = getResources().getDisplayMetrics().density;
        int margin = (int) (3 * density);
        for (int i = 0; i < count; i++) {
            ImageView dot = new ImageView(this);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT,
                    ViewGroup.LayoutParams.WRAP_CONTENT);
            lp.setMargins(margin, 0, margin, 0);
            dot.setLayoutParams(lp);
            dotsContainer.addView(dot);
        }
    }

    private void updateDots(int position) {
        for (int i = 0; i < dotsContainer.getChildCount(); i++) {
            ImageView dot = (ImageView) dotsContainer.getChildAt(i);
            dot.setImageResource(i == position
                    ? R.drawable.dot_image_active
                    : R.drawable.dot_image_inactive);
        }
    }

    // ── Sevimli (lokal) ──────────────────────────────
    private void toggleFavorite() {
        boolean nowFav = Favorites.toggle(this, itemId);
        updateFavIcon();
        Toast.makeText(this,
                nowFav ? R.string.fav_added : R.string.fav_removed,
                Toast.LENGTH_SHORT).show();
    }

    private void updateFavIcon() {
        boolean isFav = Favorites.isFavorite(this, itemId);
        btnFav.setImageResource(isFav ? R.drawable.ic_heart_filled : R.drawable.ic_heart_white);
    }

    // ── Ulashish ──────────────────────────────────────
    private void shareItem() {
        if (currentItem == null) return;
        Intent share = new Intent(Intent.ACTION_SEND);
        share.setType("text/plain");
        String text = getString(R.string.share_text,
                currentItem.title,
                "https://soqit.uz/?item=" + currentItem.id);
        share.putExtra(Intent.EXTRA_TEXT, text);
        startActivity(Intent.createChooser(share, getString(R.string.action_share)));
    }

    // ── Xabar yuborish ────────────────────────────────
    private void onMessageClick() {
        if (!Prefs.isLoggedIn(this)) { showLoginWall(R.string.login_wall_chat); return; }
        if (currentItem == null) return;
        Intent i = new Intent(this, ChatActivity.class);
        i.putExtra(ChatActivity.EXTRA_PARTNER_ID, currentItem.user_id);
        i.putExtra(ChatActivity.EXTRA_PARTNER_NAME, currentItem.user_name);
        startActivity(i);
    }

    // ── Qo'ng'iroq ────────────────────────────────────
    private void onCallClick() {
        if (!Prefs.isLoggedIn(this)) { showLoginWall(R.string.login_wall_phone); return; }
        if (currentItem == null) return;
        String phone = currentItem.user_phone;
        if (phone == null || phone.isEmpty()) {
            Toast.makeText(this, R.string.error_phone_unavailable, Toast.LENGTH_SHORT).show();
            return;
        }
        String displayPhone = "+998 " + phone;
        new AlertDialog.Builder(this)
                .setTitle(R.string.call_seller_title)
                .setMessage(displayPhone)
                .setPositiveButton(R.string.action_call, (d, w) -> {
                    Intent i = new Intent(Intent.ACTION_DIAL, Uri.parse("tel:+998" + phone));
                    startActivity(i);
                })
                .setNeutralButton(R.string.action_copy, (d, w) -> {
                    ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
                    cm.setPrimaryClip(ClipData.newPlainText("phone", "+998" + phone));
                    Toast.makeText(this, R.string.copied, Toast.LENGTH_SHORT).show();
                })
                .setNegativeButton(R.string.cancel, null)
                .show();
    }

    private void showLoginWall(int messageRes) {
        new AlertDialog.Builder(this)
                .setTitle(R.string.login_wall_title)
                .setMessage(messageRes)
                .setPositiveButton(R.string.login_button, (d, w) ->
                        startActivity(new Intent(this, LoginActivity.class)))
                .setNeutralButton(R.string.register_title, (d, w) ->
                        startActivity(new Intent(this, RegisterActivity.class)))
                .setNegativeButton(R.string.cancel, null)
                .show();
    }
}
