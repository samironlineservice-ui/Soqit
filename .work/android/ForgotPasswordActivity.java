package uz.soqit.app;

import android.content.Intent;
import android.os.Bundle;
import android.os.CountDownTimer;
import android.view.View;
import android.view.WindowManager;
import android.widget.EditText;
import android.widget.TextView;
import android.widget.Toast;
import androidx.annotation.NonNull;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsControllerCompat;
import com.google.android.material.button.MaterialButton;
import com.google.android.material.textfield.TextInputLayout;
import com.google.gson.JsonObject;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.Response;
import uz.soqit.app.api.Api;
import uz.soqit.app.api.Endpoints;
import uz.soqit.app.model.User;
import uz.soqit.app.util.Prefs;
import uz.soqit.app.util.Validators;
import uz.soqit.app.view.OtpEditText;

import java.io.IOException;
import java.util.HashMap;
import java.util.Map;

public class ForgotPasswordActivity extends AppCompatActivity {

    private TextView tvSubtitle, tvOtpExpire, tvResend, tvError;
    private TextInputLayout tilPhone, tilPassword;
    private EditText etPhone, etPassword;
    private OtpEditText otpInput;
    private MaterialButton btnSendOtp, btnVerify, btnReset;
    private View progress;

    private CountDownTimer expireTimer, resendTimer;
    private String pendingPhone998 = "";
    private String verifyToken = "";

    private enum Stage { PHONE, OTP, PASSWORD }
    private Stage stage = Stage.PHONE;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_forgot_password);
        getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        applyAuthSystemBars();

        tvSubtitle = findViewById(R.id.tv_subtitle);
        tvOtpExpire = findViewById(R.id.tv_otp_expire);
        tvResend = findViewById(R.id.tv_resend);
        tvError = findViewById(R.id.tv_error);
        tilPhone = findViewById(R.id.til_phone);
        tilPassword = findViewById(R.id.til_password);
        etPhone = findViewById(R.id.et_phone);
        etPassword = findViewById(R.id.et_password);
        otpInput = findViewById(R.id.otp_input);
        btnSendOtp = findViewById(R.id.btn_send_otp);
        btnVerify = findViewById(R.id.btn_verify);
        btnReset = findViewById(R.id.btn_reset);
        progress = findViewById(R.id.progress);

        findViewById(R.id.btn_back).setOnClickListener(v -> onBackPressed());
        btnSendOtp.setOnClickListener(v -> sendOtp());
        btnVerify.setOnClickListener(v -> {
            if (otpInput.allFilled()) verifyOtp(otpInput.getCode());
            else { otpInput.setError(); showError(getString(R.string.otp_enter_6)); }
        });
        otpInput.setOnCodeCompleteListener(this::verifyOtp);
        btnReset.setOnClickListener(v -> resetPassword());
        tvResend.setOnClickListener(v -> sendOtp());

        showStage(Stage.PHONE);
    }

    private void applyAuthSystemBars() {
        getWindow().setStatusBarColor(getColor(R.color.auth_bg));
        getWindow().setNavigationBarColor(getColor(R.color.auth_bg));
        WindowInsetsControllerCompat ctl = WindowCompat.getInsetsController(getWindow(), getWindow().getDecorView());
        if (ctl != null) {
            ctl.setAppearanceLightStatusBars(false);
            ctl.setAppearanceLightNavigationBars(false);
        }
    }

    @Override
    public void onBackPressed() {
        if (stage == Stage.OTP) {
            showStage(Stage.PHONE);
        } else if (stage == Stage.PASSWORD) {
            showStage(Stage.OTP);
        } else {
            super.onBackPressed();
        }
    }

    private void showStage(Stage s) {
        stage = s;
        clearError();
        boolean phoneStage = s == Stage.PHONE;
        boolean otpStage   = s == Stage.OTP;
        boolean pwStage    = s == Stage.PASSWORD;

        tilPhone.setVisibility(phoneStage ? View.VISIBLE : View.GONE);
        btnSendOtp.setVisibility(phoneStage ? View.VISIBLE : View.GONE);

        otpInput.setVisibility(otpStage ? View.VISIBLE : View.GONE);
        tvOtpExpire.setVisibility(otpStage ? View.VISIBLE : View.GONE);
        tvResend.setVisibility(otpStage ? View.VISIBLE : View.GONE);
        btnVerify.setVisibility(otpStage ? View.VISIBLE : View.GONE);

        tilPassword.setVisibility(pwStage ? View.VISIBLE : View.GONE);
        btnReset.setVisibility(pwStage ? View.VISIBLE : View.GONE);

        if (phoneStage) {
            tvSubtitle.setText(R.string.forgot_subtitle);
            cancelTimers();
        } else if (otpStage) {
            tvSubtitle.setText(R.string.forgot_subtitle_otp);
            otpInput.clearCode();
            otpInput.clearError();
            startExpireTimer();
            startResendTimer();
            otpInput.requestInitialFocus();
        } else {
            tvSubtitle.setText(R.string.forgot_subtitle_pw);
            cancelTimers();
            etPassword.requestFocus();
        }
    }

    private void sendOtp() {
        String ph9 = Validators.normalizePhone9(etPhone.getText().toString());
        if (!Validators.isValidPhone9(ph9)) { showError(getString(R.string.error_phone_invalid)); return; }
        pendingPhone998 = "998" + ph9;
        clearError();
        setBusy(true);

        Map<String,String> body = new HashMap<>();
        body.put("phone", pendingPhone998);
        Api.client().newCall(Api.postJson(Endpoints.SEND_OTP, body)).enqueue(new Callback() {
            @Override public void onFailure(@NonNull Call call, @NonNull IOException e) {
                runOnUiThread(() -> { setBusy(false); showError(getString(R.string.error_network)); });
            }
            @Override public void onResponse(@NonNull Call call, @NonNull Response resp) {
                String s; try { s = resp.body() != null ? resp.body().string() : ""; } catch (IOException e) { s = ""; }
                final String b = s;
                runOnUiThread(() -> {
                    setBusy(false);
                    JsonObject o = null;
                    try { o = Api.gson().fromJson(b, JsonObject.class); } catch (Exception ignore) {}
                    if (o != null && o.has("ok") && o.get("ok").getAsBoolean()) {
                        showStage(Stage.OTP);
                    } else {
                        String err = (o != null && o.has("error")) ? o.get("error").getAsString() : getString(R.string.error_unknown);
                        showError(err);
                    }
                });
            }
        });
    }

    private void verifyOtp(String code) {
        clearError();
        setBusy(true);
        Map<String,String> body = new HashMap<>();
        body.put("phone", pendingPhone998);
        body.put("code", code);
        Api.client().newCall(Api.postJson(Endpoints.VERIFY_OTP, body)).enqueue(new Callback() {
            @Override public void onFailure(@NonNull Call call, @NonNull IOException e) {
                runOnUiThread(() -> { setBusy(false); showError(getString(R.string.error_network)); });
            }
            @Override public void onResponse(@NonNull Call call, @NonNull Response resp) {
                String s; try { s = resp.body() != null ? resp.body().string() : ""; } catch (IOException e) { s = ""; }
                final String b = s;
                runOnUiThread(() -> {
                    setBusy(false);
                    JsonObject o = null;
                    try { o = Api.gson().fromJson(b, JsonObject.class); } catch (Exception ignore) {}
                    if (o != null && o.has("ok") && o.get("ok").getAsBoolean()) {
                        verifyToken = o.has("verify_token") ? o.get("verify_token").getAsString() : "";
                        showStage(Stage.PASSWORD);
                    } else {
                        String err = (o != null && o.has("error")) ? o.get("error").getAsString() : getString(R.string.error_unknown);
                        otpInput.setError();
                        showError(err);
                    }
                });
            }
        });
    }

    private void resetPassword() {
        String pw = etPassword.getText().toString();
        if (!Validators.isValidPassword(pw)) {
            showError(getString(R.string.error_password_short));
            return;
        }
        if (verifyToken.isEmpty()) {
            showError(getString(R.string.error_unknown));
            showStage(Stage.PHONE);
            return;
        }
        clearError();
        setBusy(true);
        Map<String,Object> body = new HashMap<>();
        body.put("phone", pendingPhone998);
        body.put("password", pw);
        body.put("verify_token", verifyToken);
        Api.client().newCall(Api.postJson(Endpoints.PASSWORD_RESET, body)).enqueue(new Callback() {
            @Override public void onFailure(@NonNull Call call, @NonNull IOException e) {
                runOnUiThread(() -> { setBusy(false); showError(getString(R.string.error_network)); });
            }
            @Override public void onResponse(@NonNull Call call, @NonNull Response resp) {
                String s; try { s = resp.body() != null ? resp.body().string() : ""; } catch (IOException e) { s = ""; }
                final String b = s;
                runOnUiThread(() -> handleResetResponse(b));
            }
        });
    }

    private void handleResetResponse(String body) {
        setBusy(false);
        JsonObject o = null;
        try { o = Api.gson().fromJson(body, JsonObject.class); } catch (Exception ignore) {}
        if (o != null && o.has("ok") && o.get("ok").getAsBoolean()) {
            User u = Api.gson().fromJson(o.get("user"), User.class);
            if (o.has("token")) Prefs.setAuthToken(this, o.get("token").getAsString());
            Prefs.saveUser(this, u);
            Toast.makeText(this, R.string.forgot_success, Toast.LENGTH_SHORT).show();
            Intent i = new Intent(this, MainActivity.class);
            i.addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_NEW_TASK);
            startActivity(i);
            finish();
        } else {
            String err = (o != null && o.has("error")) ? o.get("error").getAsString() : getString(R.string.error_unknown);
            showError(err);
        }
    }

    private void startExpireTimer() {
        cancelExpireTimer();
        expireTimer = new CountDownTimer(180_000, 1000) {
            @Override public void onTick(long ms) {
                long s = ms / 1000;
                tvOtpExpire.setText(getString(R.string.otp_expires_in, s/60, s%60));
                tvOtpExpire.setTextColor(getColor(s < 30 ? R.color.auth_error : R.color.auth_text_secondary));
            }
            @Override public void onFinish() {
                tvOtpExpire.setText(R.string.otp_expired);
                tvOtpExpire.setTextColor(getColor(R.color.auth_error));
            }
        }.start();
    }

    private void startResendTimer() {
        cancelResendTimer();
        tvResend.setEnabled(false);
        tvResend.setTextColor(getColor(R.color.auth_text_secondary));
        resendTimer = new CountDownTimer(60_000, 1000) {
            @Override public void onTick(long ms) {
                tvResend.setText(getString(R.string.otp_resend_wait, ms/1000));
            }
            @Override public void onFinish() {
                tvResend.setEnabled(true);
                tvResend.setTextColor(getColor(R.color.auth_link));
                tvResend.setText(R.string.otp_resend);
            }
        }.start();
    }

    private void cancelTimers()      { cancelExpireTimer(); cancelResendTimer(); }
    private void cancelExpireTimer() { if (expireTimer != null) expireTimer.cancel(); }
    private void cancelResendTimer() { if (resendTimer != null) resendTimer.cancel(); }

    @Override protected void onDestroy() { cancelTimers(); super.onDestroy(); }

    private void showError(String s) { tvError.setText(s); tvError.setVisibility(View.VISIBLE); }
    private void clearError() { tvError.setVisibility(View.GONE); }
    private void setBusy(boolean b) {
        progress.setVisibility(b ? View.VISIBLE : View.GONE);
        btnSendOtp.setEnabled(!b);
        btnVerify.setEnabled(!b);
        btnReset.setEnabled(!b);
    }
}
