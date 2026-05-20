package uz.soqit.app;

import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.text.TextUtils;
import android.view.View;
import android.view.ViewGroup;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;
import androidx.annotation.NonNull;
import androidx.appcompat.app.AppCompatActivity;
import androidx.recyclerview.widget.LinearLayoutManager;
import androidx.recyclerview.widget.RecyclerView;
import androidx.core.content.res.ResourcesCompat;
import com.google.android.material.appbar.MaterialToolbar;
import com.google.android.material.floatingactionbutton.FloatingActionButton;
import com.google.gson.Gson;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.Response;
import uz.soqit.app.adapter.MessageAdapter;
import uz.soqit.app.api.Api;
import uz.soqit.app.api.Endpoints;
import uz.soqit.app.model.MessagesResp;
import uz.soqit.app.util.InsetsHelper;
import uz.soqit.app.util.Prefs;
import uz.soqit.app.util.ReportBlockHelper;

import java.io.IOException;
import java.util.HashMap;
import java.util.Map;

public class ChatActivity extends AppCompatActivity {

    public static final String EXTRA_PARTNER_ID = "partner_id";
    public static final String EXTRA_PARTNER_NAME = "partner_name";

    private static final long POLL_INTERVAL_MS = 3000L;

    private long partnerId;
    private String partnerName;
    private long myUserId;

    private RecyclerView rv;
    private TextView tvEmpty;
    private EditText etMessage;
    private FloatingActionButton btnSend;
    private MaterialToolbar toolbar;

    private MessageAdapter adapter;

    private final Handler pollHandler = new Handler(Looper.getMainLooper());
    private final Runnable pollTask = new Runnable() {
        @Override public void run() {
            loadMessages(false);
            pollHandler.postDelayed(this, POLL_INTERVAL_MS);
        }
    };

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        partnerId = getIntent().getLongExtra(EXTRA_PARTNER_ID, -1L);
        partnerName = getIntent().getStringExtra(EXTRA_PARTNER_NAME);
        myUserId = Prefs.getUserId(this);

        if (partnerId <= 0 || myUserId <= 0) { finish(); return; }

        setContentView(R.layout.activity_chat);

        toolbar = findViewById(R.id.toolbar);
        rv = findViewById(R.id.messages_rv);
        tvEmpty = findViewById(R.id.tv_empty);
        etMessage = findViewById(R.id.et_message);
        btnSend = findViewById(R.id.btn_send);

        InsetsHelper.applyTopInset(toolbar);
        InsetsHelper.applyBottomInset(findViewById(R.id.input_bar));

        toolbar.setTitle(partnerName == null || partnerName.isEmpty()
                ? "User #" + partnerId : partnerName);
        toolbar.setNavigationOnClickListener(v -> finish());

        toolbar.inflateMenu(R.menu.menu_report_block);
        toolbar.setOnMenuItemClickListener(item -> {
            int id = item.getItemId();
            if (id == R.id.menu_report) {
                ReportBlockHelper.showReportDialog(this, ReportBlockHelper.TARGET_USER, partnerId);
                return true;
            } else if (id == R.id.menu_block) {
                ReportBlockHelper.showBlockDialog(this, partnerId, partnerName);
                return true;
            }
            return false;
        });

        LinearLayoutManager lm = new LinearLayoutManager(this);
        lm.setStackFromEnd(true);
        rv.setLayoutManager(lm);
        adapter = new MessageAdapter(myUserId);
        rv.setAdapter(adapter);

        btnSend.setOnClickListener(v -> sendMessage(etMessage.getText().toString()));

        buildQuickReplies();
        loadMessages(true);
    }

    @Override
    protected void onResume() {
        super.onResume();
        pollHandler.postDelayed(pollTask, POLL_INTERVAL_MS);
    }

    @Override
    protected void onPause() {
        pollHandler.removeCallbacks(pollTask);
        super.onPause();
    }

    private void buildQuickReplies() {
        LinearLayout container = findViewById(R.id.quick_replies_container);
        String[] replies = getResources().getStringArray(R.array.chat_quick_replies);
        float density = getResources().getDisplayMetrics().density;
        int marginEnd = (int) (8 * density);
        int padH = (int) (14 * density);
        int padV = (int) (8 * density);

        for (String reply : replies) {
            TextView chip = new TextView(this);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT,
                    ViewGroup.LayoutParams.WRAP_CONTENT);
            lp.setMarginEnd(marginEnd);
            chip.setLayoutParams(lp);
            chip.setBackgroundResource(R.drawable.bg_quick_chip);
            chip.setPadding(padH, padV, padH, padV);
            chip.setText(reply);
            chip.setTextColor(getColor(R.color.primary));
            chip.setTextSize(13);
            try { chip.setTypeface(ResourcesCompat.getFont(this, R.font.inter_bold)); }
            catch (Exception ignore) {}
            chip.setOnClickListener(v -> {
                etMessage.setText(reply);
                etMessage.setSelection(reply.length());
                sendMessage(reply);
            });
            container.addView(chip);
        }
    }

    private void loadMessages(boolean showFeedback) {
        String url = Endpoints.CONVERSATION + "?user1=" + myUserId + "&user2=" + partnerId;
        Api.client().newCall(Api.get(url)).enqueue(new Callback() {
            @Override public void onFailure(@NonNull Call call, @NonNull IOException e) {
                if (showFeedback) runOnUiThread(() ->
                        Toast.makeText(ChatActivity.this, R.string.error_network, Toast.LENGTH_SHORT).show());
            }
            @Override public void onResponse(@NonNull Call call, @NonNull Response resp) {
                String s; try { s = resp.body() != null ? resp.body().string() : ""; }
                catch (IOException e) { s = ""; }
                final String body = s;
                runOnUiThread(() -> {
                    try {
                        MessagesResp r = new Gson().fromJson(body, MessagesResp.class);
                        if (r != null && r.ok && r.messages != null) {
                            int prevSize = adapter.size();
                            adapter.submit(r.messages);
                            tvEmpty.setVisibility(r.messages.isEmpty() ? View.VISIBLE : View.GONE);
                            if (r.messages.size() > prevSize) {
                                rv.post(() -> rv.scrollToPosition(adapter.getItemCount() - 1));
                            }
                        }
                    } catch (Exception ignore) {}
                });
            }
        });
    }

    private void sendMessage(String text) {
        if (TextUtils.isEmpty(text == null ? null : text.trim())) return;
        final String trimmed = text.trim();

        btnSend.setEnabled(false);
        etMessage.setText("");

        Map<String, Object> body = new HashMap<>();
        body.put("from_id", myUserId);
        body.put("to_id", partnerId);
        body.put("text", trimmed);

        Api.client().newCall(Api.postJson(Endpoints.SEND_MESSAGE, body)).enqueue(new Callback() {
            @Override public void onFailure(@NonNull Call call, @NonNull IOException e) {
                runOnUiThread(() -> {
                    btnSend.setEnabled(true);
                    etMessage.setText(trimmed);
                    Toast.makeText(ChatActivity.this, R.string.error_network, Toast.LENGTH_SHORT).show();
                });
            }
            @Override public void onResponse(@NonNull Call call, @NonNull Response resp) {
                runOnUiThread(() -> {
                    btnSend.setEnabled(true);
                    loadMessages(false);
                });
            }
        });
    }
}
