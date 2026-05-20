package uz.soqit.app;

import android.os.Bundle;
import android.view.View;
import android.widget.Toast;
import androidx.annotation.NonNull;
import androidx.appcompat.app.AppCompatActivity;
import androidx.recyclerview.widget.LinearLayoutManager;
import androidx.recyclerview.widget.RecyclerView;
import com.google.android.material.appbar.MaterialToolbar;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.Response;
import uz.soqit.app.adapter.BlockedUserAdapter;
import uz.soqit.app.api.Api;
import uz.soqit.app.api.Endpoints;
import uz.soqit.app.model.BlockedUser;
import uz.soqit.app.model.BlockedUsersResp;
import uz.soqit.app.util.Prefs;
import uz.soqit.app.util.ReportBlockHelper;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

public class BlockedUsersActivity extends AppCompatActivity {

    private RecyclerView rv;
    private View progress, tvEmpty;
    private final List<BlockedUser> data = new ArrayList<>();
    private BlockedUserAdapter adapter;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        if (!Prefs.isLoggedIn(this)) { finish(); return; }
        setContentView(R.layout.activity_blocked_users);

        MaterialToolbar toolbar = findViewById(R.id.toolbar);
        toolbar.setNavigationOnClickListener(v -> finish());

        rv = findViewById(R.id.rv_blocked);
        progress = findViewById(R.id.progress);
        tvEmpty = findViewById(R.id.tv_empty);

        rv.setLayoutManager(new LinearLayoutManager(this));
        adapter = new BlockedUserAdapter(data, this::onUnblock);
        rv.setAdapter(adapter);

        loadBlocked();
    }

    private void loadBlocked() {
        progress.setVisibility(View.VISIBLE);
        tvEmpty.setVisibility(View.GONE);
        Api.client().newCall(Api.get(Endpoints.BLOCKED_USERS)).enqueue(new Callback() {
            @Override public void onFailure(@NonNull Call call, @NonNull IOException e) {
                runOnUiThread(() -> {
                    progress.setVisibility(View.GONE);
                    Toast.makeText(BlockedUsersActivity.this, R.string.error_network, Toast.LENGTH_SHORT).show();
                });
            }
            @Override public void onResponse(@NonNull Call call, @NonNull Response resp) {
                String s; try { s = resp.body() != null ? resp.body().string() : ""; }
                catch (IOException e) { s = ""; }
                final String body = s;
                runOnUiThread(() -> {
                    progress.setVisibility(View.GONE);
                    try {
                        BlockedUsersResp r = Api.gson().fromJson(body, BlockedUsersResp.class);
                        data.clear();
                        if (r != null && r.blocked != null) data.addAll(r.blocked);
                        adapter.notifyDataSetChanged();
                        tvEmpty.setVisibility(data.isEmpty() ? View.VISIBLE : View.GONE);
                    } catch (Exception e) {
                        tvEmpty.setVisibility(View.VISIBLE);
                    }
                });
            }
        });
    }

    private void onUnblock(BlockedUser u) {
        ReportBlockHelper.unblockUser(this, u.id, this::loadBlocked);
    }
}
