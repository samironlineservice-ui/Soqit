package uz.soqit.app;

import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.os.Environment;
import android.text.Editable;
import android.text.TextWatcher;
import android.util.Log;
import android.view.LayoutInflater;
import android.view.View;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.widget.Toast;
import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.contract.ActivityResultContracts;
import androidx.annotation.NonNull;
import androidx.appcompat.app.AlertDialog;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.content.FileProvider;
import androidx.recyclerview.widget.GridLayoutManager;
import androidx.recyclerview.widget.LinearLayoutManager;
import androidx.recyclerview.widget.RecyclerView;
import androidx.viewpager2.widget.ViewPager2;
import com.google.android.material.appbar.MaterialToolbar;
import com.google.android.material.bottomsheet.BottomSheetDialog;
import com.google.android.material.button.MaterialButton;
import com.google.android.material.progressindicator.LinearProgressIndicator;
import com.google.gson.JsonObject;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.Request;
import okhttp3.Response;
import uz.soqit.app.adapter.CategoryAdapter;
import uz.soqit.app.adapter.CityAdapter;
import uz.soqit.app.adapter.ImageCarouselAdapter;
import uz.soqit.app.adapter.ThumbnailAdapter;
import uz.soqit.app.api.Api;
import uz.soqit.app.api.Endpoints;
import uz.soqit.app.fragment.HomeFragment;
import uz.soqit.app.model.Item;
import uz.soqit.app.model.ItemResp;
import uz.soqit.app.model.User;
import uz.soqit.app.util.Cities;
import uz.soqit.app.util.ImageCompressor;
import uz.soqit.app.util.InsetsHelper;
import uz.soqit.app.util.Prefs;

import java.io.File;
import java.io.IOException;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public class PostItemActivity extends AppCompatActivity {

    public static final String EXTRA_EDIT_ITEM_ID = "edit_item_id";

    private static final String TAG = "PostItemActivity";
    private static final int MAX_IMAGES = 10;

    private long editItemId = -1L;

    // State
    private int currentStep = 1;
    private String selectedCategory = "";
    private String selectedCity = "";
    private final List<String> images = new ArrayList<>();

    // Wizard views
    private LinearProgressIndicator progressIndicator;
    private View step1, step2, step3;
    private MaterialButton btnBack, btnNext;
    private ProgressBar btnProgress;
    private MaterialToolbar toolbar;
    private View prefillOverlay;

    // Step 1
    private final CategoryAdapter categoryAdapter = new CategoryAdapter();

    // Step 2
    private RecyclerView photosRv;
    private EditText etTitle, etDesc;
    private TextView tvCity, tvFormError;
    private ThumbnailAdapter thumbAdapter;

    private final ActivityResultLauncher<String> imagePicker =
            registerForActivityResult(new ActivityResultContracts.GetMultipleContents(), uris -> {
                if (uris == null || uris.isEmpty()) return;
                int remaining = MAX_IMAGES - images.size();
                if (remaining <= 0) {
                    Toast.makeText(this,
                            getString(R.string.post_max_images, MAX_IMAGES),
                            Toast.LENGTH_SHORT).show();
                    return;
                }
                int count = Math.min(uris.size(), remaining);
                if (uris.size() > remaining) {
                    Toast.makeText(this,
                            getString(R.string.post_max_images, MAX_IMAGES),
                            Toast.LENGTH_SHORT).show();
                }
                for (int i = 0; i < count; i++) {
                    onImagePicked(uris.get(i));
                }
            });

    private Uri pendingCameraUri;
    private final ActivityResultLauncher<Uri> cameraLauncher =
            registerForActivityResult(new ActivityResultContracts.TakePicture(), success -> {
                if (success != null && success && pendingCameraUri != null) {
                    onImagePicked(pendingCameraUri);
                }
                pendingCameraUri = null;
            });

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        if (!Prefs.isLoggedIn(this)) { finish(); return; }

        editItemId = getIntent().getLongExtra(EXTRA_EDIT_ITEM_ID, -1L);
        setContentView(R.layout.activity_post_item);

        toolbar = findViewById(R.id.toolbar);
        progressIndicator = findViewById(R.id.progress_indicator);
        step1 = findViewById(R.id.step1);
        step2 = findViewById(R.id.step2);
        step3 = findViewById(R.id.step3);
        btnBack = findViewById(R.id.btn_back);
        btnNext = findViewById(R.id.btn_next);
        btnProgress = findViewById(R.id.btn_progress);
        prefillOverlay = findViewById(R.id.prefill_overlay);

        InsetsHelper.applyBottomInset(findViewById(R.id.nav_buttons));

        toolbar.setNavigationOnClickListener(v -> finish());
        toolbar.setTitle(editItemId > 0 ? R.string.edit_item_title : R.string.post_title);

        setupStep1();
        setupStep2();
        btnBack.setOnClickListener(v -> goPrev());
        btnNext.setOnClickListener(v -> goNext());

        if (editItemId > 0) {
            prefillFromItem();
        } else {
            showStep(1);
        }
    }

    private void setupStep1() {
        RecyclerView rv = step1.findViewById(R.id.cat_picker_rv);
        rv.setLayoutManager(new GridLayoutManager(this, 4));
        rv.setAdapter(categoryAdapter);
        categoryAdapter.setOnCategoryClick(key -> {
            selectedCategory = key == null ? "" : key;
            categoryAdapter.setSelected(selectedCategory.isEmpty() ? null : selectedCategory);
            updateNextEnabled();
        });
    }

    private void setupStep2() {
        photosRv = step2.findViewById(R.id.photos_rv);
        etTitle = step2.findViewById(R.id.et_title);
        etDesc = step2.findViewById(R.id.et_desc);
        tvCity = step2.findViewById(R.id.tv_city);
        tvFormError = step2.findViewById(R.id.tv_form_error);

        thumbAdapter = new ThumbnailAdapter(images, new ThumbnailAdapter.Listener() {
            @Override public void onAddClick() { showImageSourceChooser(); }
            @Override public void onRemoveClick(int position) {
                if (position >= 0 && position < images.size()) {
                    images.remove(position);
                    thumbAdapter.notifyDataSetChanged();
                    updateNextEnabled();
                }
            }
        });
        photosRv.setLayoutManager(new LinearLayoutManager(this, RecyclerView.HORIZONTAL, false));
        photosRv.setAdapter(thumbAdapter);

        TextWatcher tw = new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s,int a,int b,int c) {}
            @Override public void onTextChanged(CharSequence s,int a,int b,int c) {}
            @Override public void afterTextChanged(Editable s) { updateNextEnabled(); }
        };
        etTitle.addTextChangedListener(tw);
        tvCity.setOnClickListener(v -> openCityPicker());
    }

    private void renderStep3() {
        ViewPager2 carousel = step3.findViewById(R.id.preview_pager);
        TextView pTitle = step3.findViewById(R.id.preview_title);
        TextView pMeta = step3.findViewById(R.id.preview_meta);
        TextView pDesc = step3.findViewById(R.id.preview_desc);

        carousel.setAdapter(new ImageCarouselAdapter(new ArrayList<>(images)));

        pTitle.setText(etTitle.getText().toString().trim());
        pMeta.setText("📍 " + selectedCity + " · " + selectedCategory);
        String desc = etDesc.getText().toString().trim();
        pDesc.setText(desc.isEmpty() ? getString(R.string.detail_no_description) : desc);
    }

    private void showStep(int step) {
        currentStep = step;
        step1.setVisibility(step == 1 ? View.VISIBLE : View.GONE);
        step2.setVisibility(step == 2 ? View.VISIBLE : View.GONE);
        step3.setVisibility(step == 3 ? View.VISIBLE : View.GONE);
        progressIndicator.setProgress(step);

        btnBack.setVisibility(step == 1 ? View.GONE : View.VISIBLE);
        btnBack.setText(step == 3 ? R.string.post_btn_edit : R.string.back);
        btnNext.setText(step == 3
                ? (editItemId > 0 ? R.string.edit_save : R.string.post_btn_submit)
                : R.string.onboard_next);

        if (step == 3) renderStep3();
        updateNextEnabled();
    }

    private void goNext() {
        if (currentStep == 1) {
            if (selectedCategory.isEmpty()) return;
            showStep(2);
        } else if (currentStep == 2) {
            if (!validateStep2()) return;
            showStep(3);
        } else if (currentStep == 3) {
            submitItem();
        }
    }

    private void goPrev() {
        if (currentStep > 1) showStep(currentStep - 1);
    }

    private boolean validateStep2() {
        if (images.isEmpty()) { showFormError(R.string.post_err_no_image); return false; }
        if (etTitle.getText().toString().trim().length() < 3) { showFormError(R.string.post_err_title); return false; }
        if (selectedCity.isEmpty()) { showFormError(R.string.post_err_city); return false; }
        tvFormError.setVisibility(View.GONE);
        return true;
    }

    private void showFormError(int res) {
        tvFormError.setText(res);
        tvFormError.setVisibility(View.VISIBLE);
    }

    private void updateNextEnabled() {
        boolean enabled;
        switch (currentStep) {
            case 1: enabled = !selectedCategory.isEmpty(); break;
            case 2: enabled = !images.isEmpty()
                    && etTitle.getText().toString().trim().length() >= 3
                    && !selectedCity.isEmpty(); break;
            case 3: enabled = true; break;
            default: enabled = false;
        }
        btnNext.setEnabled(enabled);
        btnNext.setAlpha(enabled ? 1f : 0.5f);
    }

    // ── Edit mode prefill ─────────────────────────────
    private void prefillFromItem() {
        prefillOverlay.setVisibility(View.VISIBLE);
        long uid = Prefs.getUserId(this);
        Api.client().newCall(Api.get(Endpoints.item(editItemId) + "?uid=" + uid)).enqueue(new Callback() {
            @Override public void onFailure(@NonNull Call call, @NonNull IOException e) {
                runOnUiThread(() -> {
                    Toast.makeText(PostItemActivity.this, R.string.error_network, Toast.LENGTH_LONG).show();
                    finish();
                });
            }
            @Override public void onResponse(@NonNull Call call, @NonNull Response resp) {
                String s; try { s = resp.body() != null ? resp.body().string() : ""; }
                catch (IOException e) { s = ""; }
                final String body = s;
                runOnUiThread(() -> applyPrefill(body));
            }
        });
    }

    private void applyPrefill(String body) {
        try {
            ItemResp r = Api.gson().fromJson(body, ItemResp.class);
            if (r == null || !r.ok || r.item == null) {
                Toast.makeText(this, R.string.error_unknown, Toast.LENGTH_SHORT).show();
                finish();
                return;
            }
            Item it = r.item;

            selectedCategory = it.category == null ? "" : it.category;
            categoryAdapter.setSelected(selectedCategory.isEmpty() ? null : selectedCategory);

            etTitle.setText(it.title == null ? "" : it.title);
            etDesc.setText(it.description == null ? "" : it.description);

            selectedCity = it.city == null ? "" : it.city;
            if (!selectedCity.isEmpty()) {
                tvCity.setText(selectedCity);
                tvCity.setTextColor(getColor(R.color.text_primary));
            }

            if (it.images != null) {
                images.clear();
                images.addAll(it.images);
                thumbAdapter.notifyDataSetChanged();
            }

            prefillOverlay.setVisibility(View.GONE);
            showStep(1);
        } catch (Exception e) {
            Toast.makeText(this, R.string.error_unknown, Toast.LENGTH_SHORT).show();
            finish();
        }
    }

    // ── Image picker / camera chooser ──────────────────
    private void showImageSourceChooser() {
        if (images.size() >= MAX_IMAGES) {
            Toast.makeText(this,
                    getString(R.string.post_max_images, MAX_IMAGES),
                    Toast.LENGTH_SHORT).show();
            return;
        }
        CharSequence[] opts = new CharSequence[]{
                getString(R.string.image_source_camera),
                getString(R.string.image_source_gallery)
        };
        new AlertDialog.Builder(this)
                .setTitle(R.string.image_source_title)
                .setItems(opts, (dialog, which) -> {
                    if (which == 0) launchCamera();
                    else imagePicker.launch("image/*");
                })
                .show();
    }

    private void launchCamera() {
        try {
            File dir = new File(getCacheDir(), "camera");
            if (!dir.exists() && !dir.mkdirs()) {
                Toast.makeText(this, R.string.error_unknown, Toast.LENGTH_SHORT).show();
                return;
            }
            String stamp = new SimpleDateFormat("yyyyMMdd_HHmmss", Locale.US).format(new Date());
            File photoFile = new File(dir, "IMG_" + stamp + ".jpg");
            pendingCameraUri = FileProvider.getUriForFile(
                    this, getPackageName() + ".fileprovider", photoFile);
            cameraLauncher.launch(pendingCameraUri);
        } catch (Exception e) {
            Log.e(TAG, "camera launch failed", e);
            Toast.makeText(this, R.string.error_unknown, Toast.LENGTH_SHORT).show();
            pendingCameraUri = null;
        }
    }

    private void onImagePicked(Uri uri) {
        if (uri == null) return;
        Toast.makeText(this, R.string.post_compressing, Toast.LENGTH_SHORT).show();
        new Thread(() -> {
            try {
                String b64 = ImageCompressor.compressToBase64(this, uri);
                runOnUiThread(() -> {
                    images.add(b64);
                    thumbAdapter.notifyDataSetChanged();
                    photosRv.scrollToPosition(images.size() - 1);
                    updateNextEnabled();
                });
            } catch (IOException e) {
                Log.e(TAG, "compress failed", e);
                runOnUiThread(() ->
                        Toast.makeText(this, R.string.post_compress_error, Toast.LENGTH_LONG).show());
            }
        }).start();
    }

    // ── City picker ───────────────────────────────────
    private void openCityPicker() {
        BottomSheetDialog dlg = new BottomSheetDialog(this);
        View sheet = LayoutInflater.from(this).inflate(R.layout.dialog_city_picker, null);
        TextView title = sheet.findViewById(R.id.tv_picker_title);
        ImageView back = sheet.findViewById(R.id.btn_picker_back);
        RecyclerView rv = sheet.findViewById(R.id.rv_cities);
        rv.setLayoutManager(new LinearLayoutManager(this));
        showViloyatList(rv, title, back, dlg);
        dlg.setContentView(sheet);
        dlg.show();
    }

    private void showViloyatList(RecyclerView rv, TextView title, ImageView back, BottomSheetDialog dlg) {
        title.setText(R.string.city_pick_viloyat);
        back.setVisibility(View.GONE);
        rv.setAdapter(new CityAdapter(Cities.viloyatList(),
                viloyat -> showDistrictsList(viloyat, rv, title, back, dlg)));
        rv.scrollToPosition(0);
    }

    private void showDistrictsList(String viloyat, RecyclerView rv, TextView title, ImageView back, BottomSheetDialog dlg) {
        title.setText(viloyat);
        back.setVisibility(View.VISIBLE);
        back.setOnClickListener(v -> showViloyatList(rv, title, back, dlg));
        rv.setAdapter(new CityAdapter(Cities.districtsOf(viloyat), district -> {
            selectedCity = viloyat + ", " + district;
            tvCity.setText(selectedCity);
            tvCity.setTextColor(getColor(R.color.text_primary));
            updateNextEnabled();
            dlg.dismiss();
        }));
        rv.scrollToPosition(0);
    }

    // ── Submit (POST yoki PUT) ────────────────────────
    private void submitItem() {
        User u = Prefs.getUser(this);
        if (u == null) { finish(); return; }

        setBusy(true);

        Map<String, Object> body = new HashMap<>();
        body.put("title", etTitle.getText().toString().trim());
        body.put("description", etDesc.getText().toString().trim());
        body.put("category", selectedCategory);
        body.put("city", selectedCity);
        body.put("district", "");
        body.put("user_id", u.id);
        body.put("user_name", u.name);
        body.put("images", new ArrayList<>(images));

        Request req;
        if (editItemId > 0) {
            req = Api.putJson(Endpoints.item(editItemId), body);
        } else {
            req = Api.postJson(Endpoints.ITEMS, body);
        }

        Api.client().newCall(req).enqueue(new Callback() {
            @Override public void onFailure(@NonNull Call call, @NonNull IOException e) {
                runOnUiThread(() -> {
                    setBusy(false);
                    Toast.makeText(PostItemActivity.this, R.string.error_network, Toast.LENGTH_LONG).show();
                });
            }
            @Override public void onResponse(@NonNull Call call, @NonNull Response resp) {
                String s; try { s = resp.body() != null ? resp.body().string() : ""; }
                catch (IOException e) { s = ""; }
                final String body = s;
                runOnUiThread(() -> handleSubmitResponse(body));
            }
        });
    }

    private void handleSubmitResponse(String body) {
        try {
            JsonObject o = Api.gson().fromJson(body, JsonObject.class);
            if (o != null && o.has("ok") && o.get("ok").getAsBoolean()) {
                HomeFragment.shouldRefresh = true;
                int msgRes = editItemId > 0 ? R.string.edit_item_success : R.string.post_success;
                Toast.makeText(this, msgRes, Toast.LENGTH_LONG).show();
                if (editItemId > 0) {
                    finish();
                } else {
                    Intent main = new Intent(this, MainActivity.class);
                    main.addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(main);
                    finish();
                }
                return;
            }
            String err = (o != null && o.has("error")) ? o.get("error").getAsString() : getString(R.string.error_unknown);
            setBusy(false);
            Toast.makeText(this, err, Toast.LENGTH_LONG).show();
        } catch (Exception e) {
            setBusy(false);
            Toast.makeText(this, R.string.error_unknown, Toast.LENGTH_LONG).show();
        }
    }

    private void setBusy(boolean busy) {
        btnNext.setEnabled(!busy);
        btnBack.setEnabled(!busy);
        btnProgress.setVisibility(busy ? View.VISIBLE : View.GONE);
        if (busy) btnNext.setText(R.string.sending);
        else btnNext.setText(editItemId > 0 ? R.string.edit_save : R.string.post_btn_submit);
    }
}
