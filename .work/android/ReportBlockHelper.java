package uz.soqit.app.util;

import android.content.Context;
import android.content.Intent;
import android.widget.EditText;
import android.widget.Toast;
import androidx.annotation.NonNull;
import androidx.appcompat.app.AlertDialog;
import com.google.gson.JsonObject;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.Response;
import uz.soqit.app.LoginActivity;
import uz.soqit.app.R;
import uz.soqit.app.api.Api;
import uz.soqit.app.api.Endpoints;

import java.io.IOException;
import java.util.HashMap;
import java.util.Map;

/**
 * UGC: Report (shikoyat) va Block (bloklash) dialoglari uchun yagona helper.
 * ItemDetailActivity, ChatActivity, UserProfileActivity'da ishlatiladi.
 */
public final class ReportBlockHelper {

    public static final String TARGET_LISTING = "listing";
    public static final String TARGET_USER    = "user";

    private static final String[] REASON_KEYS = {
            "spam", "fraud", "inappropriate", "fake", "other"
    };

    private ReportBlockHelper() {}

    /** Foydalanuvchi auth bo'lgani'ni tekshirish. Aks holda LoginActivity ochish va false qaytarish. */
    private static boolean requireAuth(Context ctx) {
        if (Prefs.isLoggedIn(ctx)) return true;
        ctx.startActivity(new Intent(ctx, LoginActivity.class));
        return false;
    }

    /** Report dialog: sabab tanlash + ixtiyoriy tafsilot + yuborish. */
    public static void showReportDialog(@NonNull Context ctx,
                                        @NonNull String targetType,
                                        long targetId) {
        if (!requireAuth(ctx)) return;
        String[] labels = new String[]{
                ctx.getString(R.string.report_reason_spam),
                ctx.getString(R.string.report_reason_fraud),
                ctx.getString(R.string.report_reason_inappropriate),
                ctx.getString(R.string.report_reason_fake),
                ctx.getString(R.string.report_reason_other)
        };
        final int[] selected = {0};
        final EditText desc = new EditText(ctx);
        desc.setHint(R.string.report_description_hint);
        desc.setMinLines(2);
        desc.setMaxLines(4);
        int pad = (int) (16 * ctx.getResources().getDisplayMetrics().density);
        desc.setPadding(pad, pad, pad, pad);

        new AlertDialog.Builder(ctx)
                .setTitle(R.string.report_dialog_title)
                .setSingleChoiceItems(labels, selected[0], (d, which) -> selected[0] = which)
                .setView(desc)
                .setPositiveButton(R.string.report_dialog_send,
                        (d, w) -> sendReport(ctx, targetType, targetId,
                                REASON_KEYS[selected[0]], desc.getText().toString().trim()))
                .setNegativeButton(android.R.string.cancel, null)
                .show();
    }

    /** Block confirm dialog. */
    public static void showBlockDialog(@NonNull Context ctx, long userId, String userName) {
        if (!requireAuth(ctx)) return;
        String name = (userName == null || userName.isEmpty()) ? "#" + userId : userName;
        new AlertDialog.Builder(ctx)
                .setTitle(R.string.block_confirm_title)
                .setMessage(ctx.getString(R.string.block_confirm_message, name))
                .setPositiveButton(R.string.block_action,
                        (d, w) -> sendBlock(ctx, userId))
                .setNegativeButton(android.R.string.cancel, null)
                .show();
    }

    private static void sendReport(Context ctx, String type, long id, String reason, String description) {
        Map<String, Object> body = new HashMap<>();
        body.put("target_type", type);
        body.put("target_id", id);
        body.put("reason", reason);
        if (description != null && !description.isEmpty()) body.put("description", description);
        Api.client().newCall(Api.postJson(Endpoints.REPORT, body)).enqueue(new Callback() {
            @Override public void onFailure(@NonNull Call call, @NonNull IOException e) {
                postToast(ctx, R.string.error_network);
            }
            @Override public void onResponse(@NonNull Call call, @NonNull Response resp) {
                String s; try { s = resp.body() != null ? resp.body().string() : ""; }
                catch (IOException e) { s = ""; }
                JsonObject o = null;
                try { o = Api.gson().fromJson(s, JsonObject.class); } catch (Exception ignore) {}
                if (o != null && o.has("ok") && o.get("ok").getAsBoolean()) {
                    postToast(ctx, R.string.report_success_toast);
                } else {
                    postToast(ctx, R.string.error_unknown);
                }
            }
        });
    }

    private static void sendBlock(Context ctx, long userId) {
        Map<String, Object> body = new HashMap<>();
        body.put("user_id", userId);
        Api.client().newCall(Api.postJson(Endpoints.BLOCK, body)).enqueue(new Callback() {
            @Override public void onFailure(@NonNull Call call, @NonNull IOException e) {
                postToast(ctx, R.string.error_network);
            }
            @Override public void onResponse(@NonNull Call call, @NonNull Response resp) {
                String s; try { s = resp.body() != null ? resp.body().string() : ""; }
                catch (IOException e) { s = ""; }
                JsonObject o = null;
                try { o = Api.gson().fromJson(s, JsonObject.class); } catch (Exception ignore) {}
                if (o != null && o.has("ok") && o.get("ok").getAsBoolean()) {
                    postToast(ctx, R.string.block_success_toast);
                } else {
                    postToast(ctx, R.string.error_unknown);
                }
            }
        });
    }

    /** Unblock — BlockedUsersActivity'da ishlatiladi. */
    public static void unblockUser(@NonNull Context ctx, long userId, @NonNull Runnable onSuccess) {
        Map<String, Object> body = new HashMap<>();
        body.put("user_id", userId);
        Api.client().newCall(Api.postJson(Endpoints.UNBLOCK, body)).enqueue(new Callback() {
            @Override public void onFailure(@NonNull Call call, @NonNull IOException e) {
                postToast(ctx, R.string.error_network);
            }
            @Override public void onResponse(@NonNull Call call, @NonNull Response resp) {
                String s; try { s = resp.body() != null ? resp.body().string() : ""; }
                catch (IOException e) { s = ""; }
                JsonObject o = null;
                try { o = Api.gson().fromJson(s, JsonObject.class); } catch (Exception ignore) {}
                if (o != null && o.has("ok") && o.get("ok").getAsBoolean()) {
                    postToast(ctx, R.string.unblock_success_toast);
                    if (ctx instanceof android.app.Activity) {
                        ((android.app.Activity) ctx).runOnUiThread(onSuccess);
                    }
                } else {
                    postToast(ctx, R.string.error_unknown);
                }
            }
        });
    }

    private static void postToast(Context ctx, int resId) {
        if (ctx instanceof android.app.Activity) {
            ((android.app.Activity) ctx).runOnUiThread(() ->
                    Toast.makeText(ctx, resId, Toast.LENGTH_SHORT).show());
        } else {
            Toast.makeText(ctx, resId, Toast.LENGTH_SHORT).show();
        }
    }
}
