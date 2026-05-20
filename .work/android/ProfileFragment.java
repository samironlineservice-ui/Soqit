package uz.soqit.app.fragment;

import android.content.Intent;
import android.os.Bundle;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.widget.TextView;
import android.widget.Toast;
import androidx.annotation.NonNull;
import androidx.annotation.Nullable;
import androidx.appcompat.app.AlertDialog;
import androidx.fragment.app.Fragment;
import com.google.android.material.bottomnavigation.BottomNavigationView;
import com.google.android.material.button.MaterialButton;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.Response;
import uz.soqit.app.EditProfileActivity;
import uz.soqit.app.InfoActivity;
import uz.soqit.app.LoginActivity;
import uz.soqit.app.MyListingsActivity;
import uz.soqit.app.R;
import uz.soqit.app.SettingsActivity;
import uz.soqit.app.api.Api;
import uz.soqit.app.api.Endpoints;
import uz.soqit.app.model.ChatsResp;
import uz.soqit.app.model.ItemsResp;
import uz.soqit.app.model.User;
import uz.soqit.app.util.Favorites;
import uz.soqit.app.util.Prefs;

import java.io.IOException;

public class ProfileFragment extends Fragment {

    private TextView tvName, tvPhone;
    private MaterialButton btnEdit, btnGuestAuth;
    private View guestHero, header, statsRow, menuContainer;
    private View rowMyItems, rowFavorites, rowChats, rowSettings, rowHelp, rowTerms, rowPrivacy, rowAbout, rowLogout;
    private View dividerAuthed, dividerLogout;
    private TextView tvStatListings, tvStatFavorites, tvStatChats;

    @Nullable
    @Override
    public View onCreateView(@NonNull LayoutInflater inflater,
                             @Nullable ViewGroup container,
                             @Nullable Bundle savedInstanceState) {
        return inflater.inflate(R.layout.fragment_profile, container, false);
    }

    @Override
    public void onViewCreated(@NonNull View v, @Nullable Bundle s) {
        // Header (logged-in)
        tvName = v.findViewById(R.id.tv_name);
        tvPhone = v.findViewById(R.id.tv_phone);
        btnEdit = v.findViewById(R.id.btn_edit);
        header = v.findViewById(R.id.header);

        // Guest hero
        guestHero = v.findViewById(R.id.guest_hero);
        btnGuestAuth = v.findViewById(R.id.btn_guest_auth);

        // Stats
        statsRow = v.findViewById(R.id.stats_row);
        tvStatListings = v.findViewById(R.id.tv_stat_listings);
        tvStatFavorites = v.findViewById(R.id.tv_stat_favorites);
        tvStatChats = v.findViewById(R.id.tv_stat_chats);

        // Menu
        menuContainer = v.findViewById(R.id.menu);
        rowMyItems = v.findViewById(R.id.row_my_items);
        rowFavorites = v.findViewById(R.id.row_favorites);
        rowChats = v.findViewById(R.id.row_chats);
        rowSettings = v.findViewById(R.id.row_settings);
        rowHelp = v.findViewById(R.id.row_help);
        rowTerms = v.findViewById(R.id.row_terms);
        rowPrivacy = v.findViewById(R.id.row_privacy);
        rowAbout = v.findViewById(R.id.row_about);
        rowLogout = v.findViewById(R.id.row_logout);
        dividerAuthed = v.findViewById(R.id.divider_authed);
        dividerLogout = v.findViewById(R.id.divider_logout);

        // Click handlers
        btnEdit.setOnClickListener(x ->
                startActivity(new Intent(requireContext(), EditProfileActivity.class)));
        btnGuestAuth.setOnClickListener(x ->
                startActivity(new Intent(requireContext(), LoginActivity.class)));

        v.findViewById(R.id.stat_listings).setOnClickListener(x ->
                startActivity(new Intent(requireContext(), MyListingsActivity.class)));
        v.findViewById(R.id.stat_favorites).setOnClickListener(x ->
                switchTab(R.id.nav_favorites));
        v.findViewById(R.id.stat_chats).setOnClickListener(x ->
                switchTab(R.id.nav_chat));

        bindRow(rowMyItems, "📋", R.string.profile_my_items,
                () -> startActivity(new Intent(requireContext(), MyListingsActivity.class)));
        bindRow(rowFavorites, "❤️", R.string.profile_favorites,
                () -> switchTab(R.id.nav_favorites));
        bindRow(rowChats, "💬", R.string.profile_chats,
                () -> switchTab(R.id.nav_chat));
        bindRow(rowSettings, "⚙️", R.string.profile_settings,
                () -> startActivity(new Intent(requireContext(), SettingsActivity.class)));
        bindRow(rowHelp, "❓", R.string.profile_help,
                () -> Toast.makeText(requireContext(), R.string.coming_soon, Toast.LENGTH_SHORT).show());
        bindRow(rowTerms, "📜", R.string.profile_terms,
                () -> openUrl("https://soqit.uz/terms"));
        bindRow(rowPrivacy, "🔒", R.string.profile_privacy,
                () -> openUrl("https://soqit.uz/privacy"));
        bindRow(rowAbout, "ℹ️", R.string.profile_about,
                () -> openInfo(InfoActivity.TYPE_ABOUT));

        ((TextView) rowLogout.findViewById(R.id.icon)).setText("🚪");
        TextView logoutTitle = rowLogout.findViewById(R.id.title);
        logoutTitle.setText(R.string.logout);
        logoutTitle.setTextColor(getResources().getColor(R.color.error, null));
        rowLogout.setOnClickListener(x -> confirmLogout());
    }

    private void openInfo(String type) {
        Intent i = new Intent(requireContext(), InfoActivity.class);
        i.putExtra(InfoActivity.EXTRA_TYPE, type);
        startActivity(i);
    }

    private void openUrl(String url) {
        try {
            Intent i = new Intent(Intent.ACTION_VIEW, android.net.Uri.parse(url));
            i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            startActivity(i);
        } catch (Exception e) {
            Toast.makeText(requireContext(), url, Toast.LENGTH_LONG).show();
        }
    }

    @Override
    public void onResume() {
        super.onResume();
        renderState();
    }

    private void bindRow(View row, String emoji, int titleRes, Runnable action) {
        ((TextView) row.findViewById(R.id.icon)).setText(emoji);
        ((TextView) row.findViewById(R.id.title)).setText(titleRes);
        row.setOnClickListener(x -> action.run());
    }

    private void renderState() {
        User u = Prefs.getUser(requireContext());
        boolean authed = (u != null);

        guestHero.setVisibility(authed ? View.GONE : View.VISIBLE);
        header.setVisibility(authed ? View.VISIBLE : View.GONE);
        statsRow.setVisibility(authed ? View.VISIBLE : View.GONE);

        // Logged-in only menu rows
        int authedVis = authed ? View.VISIBLE : View.GONE;
        rowMyItems.setVisibility(authedVis);
        rowFavorites.setVisibility(authedVis);
        rowChats.setVisibility(authedVis);
        dividerAuthed.setVisibility(authedVis);
        dividerLogout.setVisibility(authedVis);
        rowLogout.setVisibility(authedVis);

        if (authed) {
            tvName.setText(u.name == null ? "" : u.name);
            tvPhone.setText("+998 " + (u.phone == null ? "" : u.phone));
            fetchStats(u.id);
        }
    }

    private void fetchStats(long uid) {
        int favCount = Favorites.getAll(requireContext()).size();
        tvStatFavorites.setText(String.valueOf(favCount));

        Api.client().newCall(Api.get(Endpoints.userItems(uid))).enqueue(new Callback() {
            @Override public void onFailure(@NonNull Call call, @NonNull IOException e) {}
            @Override public void onResponse(@NonNull Call call, @NonNull Response resp) {
                String s; try { s = resp.body() != null ? resp.body().string() : ""; }
                catch (IOException e) { s = ""; }
                final String body = s;
                if (!isAdded()) return;
                requireActivity().runOnUiThread(() -> {
                    try {
                        ItemsResp r = Api.gson().fromJson(body, ItemsResp.class);
                        int n = (r != null && r.items != null) ? r.items.size() : 0;
                        tvStatListings.setText(String.valueOf(n));
                    } catch (Exception ignore) {}
                });
            }
        });

        Api.client().newCall(Api.get(Endpoints.chats(uid))).enqueue(new Callback() {
            @Override public void onFailure(@NonNull Call call, @NonNull IOException e) {}
            @Override public void onResponse(@NonNull Call call, @NonNull Response resp) {
                String s; try { s = resp.body() != null ? resp.body().string() : ""; }
                catch (IOException e) { s = ""; }
                final String body = s;
                if (!isAdded()) return;
                requireActivity().runOnUiThread(() -> {
                    try {
                        ChatsResp r = Api.gson().fromJson(body, ChatsResp.class);
                        int n = (r != null && r.chats != null) ? r.chats.size() : 0;
                        tvStatChats.setText(String.valueOf(n));
                    } catch (Exception ignore) {}
                });
            }
        });
    }

    private void switchTab(int navId) {
        BottomNavigationView nav = requireActivity().findViewById(R.id.bottom_nav);
        if (nav != null) nav.setSelectedItemId(navId);
    }

    private void confirmLogout() {
        new AlertDialog.Builder(requireContext())
                .setTitle(R.string.logout_confirm_title)
                .setMessage(R.string.logout_confirm_msg)
                .setPositiveButton(R.string.logout, (d, w) -> {
                    Prefs.clearUser(requireContext());
                    renderState();
                })
                .setNegativeButton(R.string.cancel, null)
                .show();
    }
}
