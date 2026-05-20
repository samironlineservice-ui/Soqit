package uz.soqit.app.adapter;

import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.widget.TextView;
import androidx.annotation.NonNull;
import androidx.recyclerview.widget.RecyclerView;
import com.google.android.material.button.MaterialButton;
import uz.soqit.app.R;
import uz.soqit.app.model.BlockedUser;

import java.util.List;

public class BlockedUserAdapter extends RecyclerView.Adapter<BlockedUserAdapter.VH> {

    public interface OnUnblockListener { void onUnblock(BlockedUser u); }

    private final List<BlockedUser> items;
    private final OnUnblockListener listener;

    public BlockedUserAdapter(List<BlockedUser> items, OnUnblockListener listener) {
        this.items = items;
        this.listener = listener;
    }

    @NonNull @Override
    public VH onCreateViewHolder(@NonNull ViewGroup parent, int viewType) {
        View v = LayoutInflater.from(parent.getContext())
                .inflate(R.layout.item_blocked_user, parent, false);
        return new VH(v);
    }

    @Override
    public void onBindViewHolder(@NonNull VH h, int pos) {
        BlockedUser u = items.get(pos);
        h.tvName.setText(u.name == null ? "" : u.name);
        h.tvPhone.setText("+998 " + (u.phone == null ? "" : u.phone));
        h.btnUnblock.setOnClickListener(v -> { if (listener != null) listener.onUnblock(u); });
    }

    @Override public int getItemCount() { return items == null ? 0 : items.size(); }

    static class VH extends RecyclerView.ViewHolder {
        final TextView tvName, tvPhone;
        final MaterialButton btnUnblock;
        VH(@NonNull View v) {
            super(v);
            tvName = v.findViewById(R.id.tv_name);
            tvPhone = v.findViewById(R.id.tv_phone);
            btnUnblock = v.findViewById(R.id.btn_unblock);
        }
    }
}
