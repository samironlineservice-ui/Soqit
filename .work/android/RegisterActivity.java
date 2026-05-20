package uz.soqit.app;

import android.content.Intent;
import android.os.Bundle;
import android.os.CountDownTimer;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.View;
import android.view.WindowManager;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.TextView;
import android.widget.Toast;
import androidx.annotation.NonNull;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsControllerCompat;
import com.google.android.material.button.MaterialButton;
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

public class RegisterActivity extends AppCompatActivity {

    // Form
    private View formContainer;
    private EditText etPhone, etName, etPassword;
    private TextView tvFormError;
    private CheckBox cbAgree;
    private MaterialButton btnSendOtp, btnGoogle;
    private TextView tvLoginLink;

    // OTP
    private View otpContainer;
    private TextView tvOtpPhone, tvOtpExpire, tvResend, tvOtpError;
    private OtpEditText otpInput;
    private MaterialButton btnVerify;
    private View otpProgress;

    private CountDownTimer expireTimer, resendTimer;
    private String pendingPhone998 = "";

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_register);
        getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        applyAuthSystemBars();
        bindForm();
        bindOtp();
        showForm();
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

    private void bindForm() {
        formContainer = findViewById(R.id.form_container);
        etPhone = findViewById(R.id.et_phone);
        etName = findViewById(R.id.et_name);
        etPassword = findViewById(R.id.et_password);
        cbAgree = findViewById(R.id.cb_agree);
        btnSendOtp = findViewById(R.id.btn_send_otp);
        btnGoogle = findViewById(R.id.btn_google);
        tvFormError = findViewById(R.id.tv_form_error);
        tvLoginLink = findViewById(R.id.tv_login_link);
        findViewById(R.id.btn_back).setOnClickListener(v -> finish());

        TextWatcher tw = new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s,int a,int b,int c) {}
            @Override public void onTextChanged(CharSequence s,int a,int b,int c) {}
            @Override public void afterTextChanged(Editable s) { updateSubmitState(); }
        };
        etPhone.addTextChangedListener(tw);
        etName.addTextChangedListener(tw);
        etPassword.addTextChangedListener(tw);
        cbAgree.setOnCheckedChangeListener((b,c) -> updateSubmitState());

        btnSendOtp.setOnClickListener(v -> sendOtp());
        tvLoginLink.setOnClickListener(v -> finish());
        btnGoogle.setOnClickListener(v ->
                Toast.makeText(this, R.string.auth_google_soon, Toast.LENGTH_SHORT).show());

        updateSubmitState();
    }

    private void bindOtp() {
        otpContainer = findViewById(R.id.otp_container);
        tvOtpPhone = findViewById(R.id.tv_otp_phone);
        tvOtpExpire = findViewById(R.id.tv_otp_expire);
        tvResend = findViewById(R.id.tv_resend);
        tvOtpError = findViewById(R.id.tv_otp_error);
        otpInput = findViewById(R.id.otp_input);
        btnVerify = findViewById(R.id.btn_verify);
        otpProgress = findViewById(R.id.otp_progress);

        findViewById(R.id.btn_otp_back).setOnClickListener(v -> showForm());
        otpInput.setOnCodeCompleteListener(this::verifyAndRegister);
        btnVerify.setOnClickListener(v -> {
            if (otpInput.allFilled()) verifyAndRegister(otpInput.getCode());
            else { otpInput.setError(); showOtpError(getString(R.string.otp_enter_6)); }
        });
        tvResend.setOnClickListener(v -> sendOtp());
    }

    private void updateSubmitState() {
        String ph = etPhone.getText().toString();
        String nm = etName.getText().toString().trim();
        String pw = etPassword.getText().toString();
        boolean ok = Validators.isValidPhone9(ph)
                && nm.length() >= 2
                && Validators.isValidPassword(pw)
                && cbAgree.isChecked();
        btnSendOtp.setEnabled(ok);
        btnSendOtp.setAlpha(ok ? 1f : 0.5f);
    }

    // ── Form / OTP holatlar ──────────────────────────────
    private void showForm() {
        cancelTimers();
        formContainer.setVisibility(View.VISIBLE);
        otpContainer.setVisibility(View.GONE);
    }

    private void showOtp() {
        formContainer.setVisibility(View.GONE);
        otpContainer.setVisibility(View.VISIBLE);
        tvOtpPhone.setText(getString(R.string.otp_sent_to, formatPhoneDisplay(pendingPhone998)));
        otpInput.clearCode();
        otpInput.clearError();
        clearOtpError();
        startExpireTimer();
        startResendTimer();
        otpInput.requestInitialFocus();
    }

    private String formatPhoneDisplay(String p998) {
        if (p998.length() != 12) return "+" + p998;
        return "+" + p998.substring(0,3) + " " + p998.substring(3,5) + " "
                + p998.substring(5,8) + " " + p998.substring(8,10) + " " + p998.substring(10,12);
    }

    // ── API chaqiriqlar ─────────────────────────────────
    private void sendOtp() {
        String ph9 = Validators.normalizePhone9(etPhone.getText().toString());
        if (!Validators.isValidPhone9(ph9)) { showFormError(getString(R.string.error_phone_invalid)); return; }
        pendingPhone998 = "998" + ph9;
        clearFormError();
        setFormBusy(true);

        Map<String,String> body = new HashMap<>();
        body.put("phone", pendingPhone998);

        Api.client().newCall(Api.postJson(Endpoints.SEND_OTP, body)).enqueue(new Callback() {
            @Override public void onFailure(@NonNull Call call, @NonNull IOException e) {
                runOnUiThread(() -> { setFormBusy(false); showFormError(getString(R.string.error_network)); });
            }
            @Override public void onResponse(@NonNull Call call, @NonNull Response resp) {
                String s; try { s = resp.body() != null ? resp.body().string() : ""; } catch (IOException e) { s = ""; }
                final String body = s;
                runOnUiThread(() -> {
                    setFormBusy(false);
                    JsonObject o = null;
                    try { o = Api.gson().fromJson(body, JsonObject.class); } catch (Exception ignore) {}
                    if (o != null && o.has("ok") && o.get("ok").getAsBoolean()) showOtp();
                    else {
                        String err = (o != null && o.has("error")) ? o.get("error").getAsString() : getString(R.string.error_unknown);
                        showFormError(err);
                    }
                });
            }
        });
    }

    private void verifyAndRegister(String code) {
        clearOtpError();
        setOtpBusy(true);
        Map<String,String> body = new HashMap<>();
        body.put("phone", pendingPhone998);
        body.put("code", code);
        Api.client().newCall(Api.postJson(Endpoints.VERIFY_OTP, body)).enqueue(new Callback() {
            @Override public void onFailure(@NonNull Call call, @NonNull IOException e) {
                runOnUiThread(() -> { setOtpBusy(false); showOtpError(getString(R.string.error_network)); });
            }
            @Override public void onResponse(@NonNull Call call, @NonNull Response resp) {
                String s; try { s = resp.body() != null ? resp.body().string() : ""; } catch (IOException e) { s = ""; }
                final String body = s;
                runOnUiThread(() -> handleVerifyResponse(body));
            }
        });
    }

    private void handleVerifyResponse(String body) {
        JsonObject o = null;
        try { o = Api.gson().fromJson(body, JsonObject.class); } catch (Exception ignore) {}
        if (o != null && o.has("ok") && o.get("ok").getAsBoolean()) {
            String token = o.get("verify_token").getAsString();
            callRegister(token);
        } else {
            setOtpBusy(false);
            String err = (o != null && o.has("error")) ? o.get("error").getAsString() : getString(R.string.error_unknown);
            otpInput.setError();
            showOtpError(err);
        }
    }

    private void callRegister(String verifyToken) {
        Map<String,Object> body = new HashMap<>();
        body.put("name", etName.getText().toString().trim());
        body.put("phone", pendingPhone998);
        body.put("password", etPassword.getText().toString());
        body.put("verify_token", verifyToken);
        Api.client().newCall(Api.postJson(Endpoints.REGISTER, body)).enqueue(new Callback() {
            @Override public void onFailure(@NonNull Call call, @NonNull IOException e) {
                runOnUiThread(() -> { setOtpBusy(false); showOtpError(getString(R.string.error_network)); });
            }
            @Override public void onResponse(@NonNull Call call, @NonNull Response resp) {
                String s; try { s = resp.body() != null ? resp.body().string() : ""; } catch (IOException e) { s = ""; }
                final String b = s;
                runOnUiThread(() -> handleRegisterResponse(b));
            }
        });
    }

    private void handleRegisterResponse(String body) {
        setOtpBusy(false);
        JsonObject o = null;
        try { o = Api.gson().fromJson(body, JsonObject.class); } catch (Exception ignore) {}
        if (o != null && o.has("ok") && o.get("ok").getAsBoolean()) {
            User u = Api.gson().fromJson(o.get("user"), User.class);
            if (o.has("token")) Prefs.setAuthToken(this, o.get("token").getAsString());
            Prefs.saveUser(this, u);
            Toast.makeText(this, getString(R.string.welcome_back, u.name), Toast.LENGTH_SHORT).show();
            Intent i = new Intent(this, MainActivity.class);
            i.addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_NEW_TASK);
            startActivity(i);
            finish();
        } else {
            String err = (o != null && o.has("error")) ? o.get("error").getAsString() : getString(R.string.error_unknown);
            showOtpError(err);
        }
    }

    // ── Timers ──────────────────────────────────────────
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

    // ── UI yordamchilari ────────────────────────────────
    private void showFormError(String s) { tvFormError.setText(s); tvFormError.setVisibility(View.VISIBLE); }
    private void clearFormError() { tvFormError.setVisibility(View.GONE); }
    private void setFormBusy(boolean b) {
        btnSendOtp.setEnabled(!b);
        btnSendOtp.setText(b ? R.string.sending : R.string.btn_get_sms);
    }
    private void showOtpError(String s) { tvOtpError.setText(s); tvOtpError.setVisibility(View.VISIBLE); }
    private void clearOtpError() { tvOtpError.setVisibility(View.GONE); }
    private void setOtpBusy(boolean b) {
        otpProgress.setVisibility(b ? View.VISIBLE : View.GONE);
        btnVerify.setEnabled(!b);
    }
}
