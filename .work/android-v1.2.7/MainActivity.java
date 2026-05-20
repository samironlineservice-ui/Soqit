package uz.soqit.app;

import android.content.Intent;
import android.os.Bundle;
import android.view.MenuItem;
import android.view.View;
import android.widget.TextView;
import android.widget.EditText;
import android.view.inputmethod.InputMethodManager;
import android.os.Looper;
import android.os.Handler;
import android.widget.Toast;
import androidx.annotation.NonNull;
import androidx.appcompat.app.ActionBarDrawerToggle;
import androidx.appcompat.app.AlertDialog;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.view.GravityCompat;
import androidx.drawerlayout.widget.DrawerLayout;
import androidx.fragment.app.Fragment;
import uz.soqit.app.api.Api;
import uz.soqit.app.util.InsetsHelper;
import androidx.core.view.MenuItemCompat;
import android.view.Menu;
import com.google.android.material.appbar.MaterialToolbar;
import com.google.android.material.bottomnavigation.BottomNavigationView;
import com.google.android.material.floatingactionbutton.FloatingActionButton;
import com.google.android.material.navigation.NavigationView;
import uz.soqit.app.fragment.ChatListFragment;
import uz.soqit.app.fragment.FavoritesFragment;
import uz.soqit.app.fragment.HomeFragment;
import uz.soqit.app.fragment.ProfileFragment;
import uz.soqit.app.model.User;
import uz.soqit.app.util.Prefs;

public class MainActivity extends AppCompatActivity {

    private DrawerLayout drawer;
    private NavigationView navView;
    private BottomNavigationView bottomNav;
    private MaterialToolbar toolbar;
    private TextView notifBadge;
    private int lastBadgeCount = -1;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);

        drawer = findViewById(R.id.drawer_layout);
        navView = findViewById(R.id.nav_view);
        bottomNav = findViewById(R.id.bottom_nav);
        toolbar = findViewById(R.id.toolbar);
        FloatingActionButton fab = findViewById(R.id.fab_add);

        InsetsHelper.applyBottomInset(bottomNav);

        setSupportActionBar(toolbar);
        if (getSupportActionBar() != null) {
            getSupportActionBar().setDisplayShowTitleEnabled(false);
        }

        // Drawer toggle
        ActionBarDrawerToggle toggle = new ActionBarDrawerToggle(
                this, drawer, toolbar,
                R.string.drawer_open, R.string.drawer_close);
        drawer.addDrawerListener(toggle);
        toggle.setDrawerIndicatorEnabled(false);
        toolbar.setNavigationOnClickListener(v -> drawer.openDrawer(GravityCompat.START));


        // Bottom nav
        bottomNav.setOnItemSelectedListener(item -> {
            int id = item.getItemId();
            android.view.View tabView = bottomNav.findViewById(id);
            if (tabView != null) {
                tabView.animate().scaleX(1.15f).scaleY(1.15f).setDuration(120)
                    .withEndAction(() -> tabView.animate().scaleX(1f).scaleY(1f).setDuration(120).start())
                    .start();
            }
            if (id == R.id.nav_home)      return swap(new HomeFragment());
            if (id == R.id.nav_chat)      return swap(new ChatListFragment());
            if (id == R.id.nav_favorites) return swap(new FavoritesFragment());
            if (id == R.id.nav_profile)   return swap(new ProfileFragment());
            return false;
        });

        // FAB → e'lon qo'shish (login bo'lsa darhol, mehmon bo'lsa wall)
        fab.setOnClickListener(v -> {
            if (Prefs.isLoggedIn(this)) {
                startActivity(new Intent(this, PostItemActivity.class));
            } else {
                requireLogin(R.string.login_wall_post);
            }
        });

        // Drawer menu
        navView.setNavigationItemSelectedListener(this::onDrawerMenu);
        renderDrawerHeader();

        if (savedInstanceState == null) {
            swap(new HomeFragment());
            bottomNav.setSelectedItemId(R.id.nav_home);
        }
    }

    @Override
    public boolean onCreateOptionsMenu(Menu menu) {
        getMenuInflater().inflate(R.menu.toolbar, menu);
        // Custom action layout — actionView ichidagi ImageView'ga click qoshamiz
        MenuItem notifItem = menu.findItem(R.id.action_notifications);
        if (notifItem != null) {
            View actionView = notifItem.getActionView();
            if (actionView != null) {
                View bell = actionView.findViewById(R.id.btn_notif_icon);
                if (bell != null) {
                    bell.setOnClickListener(v ->
                            startActivity(new Intent(this, NotificationsActivity.class)));
                }
                notifBadge = actionView.findViewById(R.id.tv_notif_badge);
            }
        }
        updateNotifBadge();
        return true;
    }

    @Override
    protected void onResume() {
        super.onResume();
        renderDrawerHeader();
        updateNotifBadge();
        badgePollHandler.removeCallbacks(badgePollTask);
        badgePollHandler.postDelayed(badgePollTask, 30_000L);
    }

    @Override
    protected void onPause() {
        badgePollHandler.removeCallbacks(badgePollTask);
        super.onPause();
    }

    private boolean swap(@NonNull Fragment f) {
        getSupportFragmentManager()
                .beginTransaction()
                .replace(R.id.fragment_container, f)
                .commit();
        return true;
    }

    /** Login talab qiluvchi tab'lar uchun (chat). Mehmon bo'lsa wall ko'rsatadi. */
    private boolean swapWithLoginGate(@NonNull Fragment f) {
        if (!Prefs.isLoggedIn(this)) {
            requireLogin(R.string.login_wall_chat);
            return false; // tab tanlanmaydi
        }
        return swap(f);
    }

    private void requireLogin(int messageRes) {
        if (Prefs.isLoggedIn(this)) return;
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

    private boolean onToolbarMenu(MenuItem item) {
        int id = item.getItemId();
        if (id == R.id.action_notifications) {
            startActivity(new Intent(this, NotificationsActivity.class));
            return true;
        }
        return false;
    }

    private boolean onDrawerMenu(@NonNull MenuItem item) {
        int id = item.getItemId();
        drawer.closeDrawer(GravityCompat.START);

        if (id == R.id.menu_home) {
            bottomNav.setSelectedItemId(R.id.nav_home);
            return true;
        }
        if (id == R.id.menu_categories) {
            // Bosh sahifaga otadi — kategoriyalar grid'i shu yerda
            bottomNav.setSelectedItemId(R.id.nav_home);
            return true;
        }
        if (id == R.id.menu_language) {
            startActivity(new Intent(this, SettingsActivity.class));
            return true;
        }
        if (id == R.id.menu_contact) {
            Intent email = new Intent(Intent.ACTION_SENDTO,
                    android.net.Uri.parse("mailto:qadriyatmedia@gmail.com"));
            try { startActivity(Intent.createChooser(email, getString(R.string.menu_contact))); }
            catch (Exception ignore) { Toast.makeText(this, "qadriyatmedia@gmail.com", Toast.LENGTH_LONG).show(); }
            return true;
        }
        if (id == R.id.menu_terms) {
            openWebPage("https://soqit.uz/terms");
            return true;
        }
        if (id == R.id.menu_privacy) {
            openWebPage("https://soqit.uz/privacy");
            return true;
        }
        if (id == R.id.menu_logout) {
            if (Prefs.isLoggedIn(this)) {
                new AlertDialog.Builder(this)
                        .setTitle(R.string.logout_confirm_title)
                        .setMessage(R.string.logout_confirm_msg)
                        .setPositiveButton(R.string.logout, (d, w) -> {
                            Prefs.clearUser(this);
                            renderDrawerHeader();
                        })
                        .setNegativeButton(R.string.cancel, null)
                        .show();
            } else {
                startActivity(new Intent(this, LoginActivity.class));
            }
            return true;
        }
        Toast.makeText(this, R.string.coming_soon, Toast.LENGTH_SHORT).show();
        return true;
    }

    private void renderDrawerHeader() {
        View header = navView.getHeaderView(0);
        TextView tvName = header.findViewById(R.id.tv_drawer_name);
        TextView tvPhone = header.findViewById(R.id.tv_drawer_phone);

        User u = Prefs.getUser(this);
        if (u != null) {
            tvName.setText(u.name);
            tvPhone.setText(getString(R.string.phone_with_prefix, u.phone));
        } else {
            tvName.setText(R.string.guest_mode);
            tvPhone.setText("");
        }

        // Logout/Login menu item label
        MenuItem logoutItem = navView.getMenu().findItem(R.id.menu_logout);
        if (logoutItem != null) {
            logoutItem.setTitle(Prefs.isLoggedIn(this) ? R.string.logout : R.string.login_button);
        }
    }


    /** Bildirishnoma badge'ni yangilash — server'dan unread count olamiz. */
    private void updateNotifBadge() {
        if (notifBadge == null) return;
        if (!Prefs.isLoggedIn(this)) {
            notifBadge.setVisibility(View.GONE);
            return;
        }
        long uid = Prefs.getUserId(this);
        String url = uz.soqit.app.api.Endpoints.NOTIF_UNREAD + "?uid=" + uid;
        Api.client().newCall(Api.get(url)).enqueue(new okhttp3.Callback() {
            @Override public void onFailure(@NonNull okhttp3.Call call, @NonNull java.io.IOException e) {}
            @Override public void onResponse(@NonNull okhttp3.Call call, @NonNull okhttp3.Response resp) {
                String s; try { s = resp.body() != null ? resp.body().string() : ""; }
                catch (java.io.IOException e) { s = ""; }
                final String body = s;
                runOnUiThread(() -> {
                    try {
                        uz.soqit.app.model.UnreadResp r = Api.gson().fromJson(body, uz.soqit.app.model.UnreadResp.class);
                        int newCount = (r != null && r.ok) ? r.count : 0;
                        if (newCount > 0) {
                            notifBadge.setText(newCount > 9 ? "9+" : String.valueOf(newCount));
                            notifBadge.setVisibility(View.VISIBLE);
                            if (lastBadgeCount >= 0 && newCount > lastBadgeCount) {
                                notifBadge.startAnimation(android.view.animation.AnimationUtils.loadAnimation(MainActivity.this, R.anim.pulse));
                            }
                        } else {
                            notifBadge.setVisibility(View.GONE);
                        }
                        lastBadgeCount = newCount;
                    } catch (Exception ignore) {
                        notifBadge.setVisibility(View.GONE);
                    }
                });
            }
        });
    }

    /** 30 sek polling. */
    private final android.os.Handler badgePollHandler = new android.os.Handler(android.os.Looper.getMainLooper());
    private final Runnable badgePollTask = new Runnable() {
        @Override public void run() {
            updateNotifBadge();
            badgePollHandler.postDelayed(this, 30_000L);
        }
    };

    @Override
    public void onBackPressed() {
        if (drawer.isDrawerOpen(GravityCompat.START)) {
            drawer.closeDrawer(GravityCompat.START);
        } else if (bottomNav.getSelectedItemId() != R.id.nav_home) {
            bottomNav.setSelectedItemId(R.id.nav_home);
        } else {
            super.onBackPressed();
        }
    }

    private void openWebPage(String url) {
        try {
            Intent i = new Intent(Intent.ACTION_VIEW, android.net.Uri.parse(url));
            i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            startActivity(i);
        } catch (Exception e) {
            Toast.makeText(this, url, Toast.LENGTH_LONG).show();
        }
    }
}
