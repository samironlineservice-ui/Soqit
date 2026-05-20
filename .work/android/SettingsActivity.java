package uz.soqit.app;

import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.view.View;
import android.widget.RadioButton;
import android.widget.RadioGroup;
import android.widget.TextView;
import androidx.appcompat.app.AppCompatActivity;
import androidx.appcompat.app.AppCompatDelegate;
import androidx.core.os.LocaleListCompat;
import com.google.android.material.appbar.MaterialToolbar;
import uz.soqit.app.util.Prefs;

public class SettingsActivity extends AppCompatActivity {

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_settings);

        ((MaterialToolbar) findViewById(R.id.toolbar)).setNavigationOnClickListener(v -> finish());

        // Til
        RadioGroup rgLang = findViewById(R.id.rg_lang);
        RadioButton rbUz = findViewById(R.id.rb_lang_uz);
        RadioButton rbRu = findViewById(R.id.rb_lang_ru);
        RadioButton rbEn = findViewById(R.id.rb_lang_en);

        String current = Prefs.getLang(this);
        if ("ru".equals(current)) rbRu.setChecked(true);
        else if ("en".equals(current)) rbEn.setChecked(true);
        else rbUz.setChecked(true);

        rgLang.setOnCheckedChangeListener((group, checkedId) -> {
            String lang = checkedId == R.id.rb_lang_ru ? "ru"
                    : checkedId == R.id.rb_lang_en ? "en"
                    : "uz";
            if (lang.equals(Prefs.getLang(this))) return;
            Prefs.setLang(this, lang);
            AppCompatDelegate.setApplicationLocales(LocaleListCompat.forLanguageTags(lang));
            // MainActivity'ni qayta yuklash uchun
            Intent main = new Intent(this, MainActivity.class);
            main.addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_NEW_TASK);
            startActivity(main);
            finish();
        });

        // Versiya
        TextView tvVersion = findViewById(R.id.tv_version);
        tvVersion.setText(BuildConfig.VERSION_NAME);

        // Bloklangan foydalanuvchilar
        findViewById(R.id.row_blocked).setOnClickListener(v ->
                startActivity(new Intent(this, BlockedUsersActivity.class)));

        // Contact (email)
        findViewById(R.id.row_contact).setOnClickListener(v -> {
            Intent email = new Intent(Intent.ACTION_SENDTO,
                    Uri.parse("mailto:" + getString(R.string.settings_contact_email)));
            startActivity(Intent.createChooser(email, getString(R.string.settings_contact)));
        });

        // Telegram
        findViewById(R.id.row_telegram).setOnClickListener(v -> {
            String handle = getString(R.string.settings_contact_telegram).replace("@", "");
            Intent tg = new Intent(Intent.ACTION_VIEW, Uri.parse("https://t.me/" + handle));
            try {
                startActivity(tg);
            } catch (Exception e) {
                android.widget.Toast.makeText(this, getString(R.string.settings_contact_telegram),
                        android.widget.Toast.LENGTH_LONG).show();
            }
        });
    }
}
