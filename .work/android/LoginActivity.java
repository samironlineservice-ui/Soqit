package uz.soqit.app;

import android.content.Intent;
import android.os.Bundle;
import android.view.View;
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
import okhttp3.Request;
import okhttp3.Response;
import uz.soqit.app.api.Api;
import uz.soqit.app.api.Endpoints;
import uz.soqit.app.model.User;
import uz.soqit.app.util.Prefs;
import uz.soqit.app.util.Validators;

import java.io.IOException;
import java.util.HashMap;
import java.util.Map;

public class LoginActivity extends AppCompatActivity {

    private EditText etPhone, etPassword;
    private MaterialButton btnLogin, btnGoogle;
    private TextView tvError, tvRegisterLink;
    private View progress;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_login);
        applyAuthSystemBars();

        etPhone = findViewById(R.id.et_phone);
        etPassword = findViewById(R.id.et_password);
        btnLogin = findViewById(R.id.btn_login);
        btnGoogle = findViewById(R.id.btn_google);
        tvError = findViewById(R.id.tv_error);
        tvRegisterLink = findViewById(R.id.tv_register_link);
        progress = findViewById(R.id.progress);

        btnLogin.setOnClickListener(v -> doLogin());
        tvRegisterLink.setOnClickListener(v ->
                startActivity(new Intent(this, RegisterActivity.class)));

        findViewById(R.id.tv_forgot).setOnClickListener(v ->
                startActivity(new Intent(this, ForgotPasswordActivity.class)));

        btnGoogle.setOnClickListener(v ->
                Toast.makeText(this, R.string.auth_google_soon, Toast.LENGTH_SHORT).show());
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

    private void doLogin() {
        String phone = Validators.normalizePhone9(etPhone.getText().toString());
        String pw = etPassword.getText().toString();
        clearError();

        if (!Validators.isValidPhone9(phone)) {
            showError(getString(R.string.error_phone_invalid));
            return;
        }
        if (!Validators.isValidPassword(pw)) {
            showError(getString(R.string.error_password_short));
            return;
        }

        setBusy(true);

        Map<String, String> body = new HashMap<>();
        body.put("phone", phone);
        body.put("password", pw);

        Request req = Api.postJson(Endpoints.LOGIN, body);
        Api.client().newCall(req).enqueue(new Callback() {
            @Override
            public void onFailure(@NonNull Call call, @NonNull IOException e) {
                runOnUiThread(() -> {
                    setBusy(false);
                    showError(getString(R.string.error_network));
                });
            }

            @Override
            public void onResponse(@NonNull Call call, @NonNull Response response) {
                String body;
                try { body = response.body() != null ? response.body().string() : ""; }
                catch (IOException e) { body = ""; }
                final String finalBody = body;
                runOnUiThread(() -> {
                    setBusy(false);
                    handleResponse(finalBody);
                });
            }
        });
    }

    private void handleResponse(String body) {
        try {
            JsonObject obj = Api.gson().fromJson(body, JsonObject.class);
            if (obj != null && obj.has("ok") && obj.get("ok").getAsBoolean()) {
                User user = Api.gson().fromJson(obj.get("user"), User.class);
                if (obj.has("token")) Prefs.setAuthToken(this, obj.get("token").getAsString());
                Prefs.saveUser(this, user);
                Toast.makeText(this, getString(R.string.welcome_back, user.name), Toast.LENGTH_SHORT).show();
                Intent main = new Intent(this, MainActivity.class);
                main.addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_NEW_TASK);
                startActivity(main);
                finish();
            } else {
                String err = (obj != null && obj.has("error"))
                        ? obj.get("error").getAsString()
                        : getString(R.string.error_unknown);
                showError(err);
            }
        } catch (Exception e) {
            showError(getString(R.string.error_unknown));
        }
    }

    private void showError(String msg) {
        tvError.setText(msg);
        tvError.setVisibility(View.VISIBLE);
    }

    private void clearError() {
        tvError.setVisibility(View.GONE);
    }

    private void setBusy(boolean busy) {
        progress.setVisibility(busy ? View.VISIBLE : View.GONE);
        btnLogin.setEnabled(!busy);
    }
}
