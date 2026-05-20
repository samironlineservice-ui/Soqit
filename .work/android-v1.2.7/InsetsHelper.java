package uz.soqit.app.util;

import android.view.View;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;

/**
 * Android 15 (targetSdk 35) edge-to-edge majburiy holatda
 * tizim navigation bar va keyboard tepasida sticky bottom
 * elementlarni (chat input, action bar, bottom nav) joylashtirish.
 *
 * Tavsiya: activity onCreate'da bittadan chaqirish — root view bo'lmasligi kerak,
 * faqat bottom view (input_bar, action_bar, bottom_nav).
 */
public final class InsetsHelper {
    private InsetsHelper() {}

    public static void applyBottomInset(View view) {
        if (view == null) return;
        final int paddingLeft = view.getPaddingLeft();
        final int paddingTop = view.getPaddingTop();
        final int paddingRight = view.getPaddingRight();
        final int paddingBottom = view.getPaddingBottom();
        ViewCompat.setOnApplyWindowInsetsListener(view, (v, insets) -> {
            Insets sys = insets.getInsets(WindowInsetsCompat.Type.systemBars());
            Insets ime = insets.getInsets(WindowInsetsCompat.Type.ime());
            int bottom = Math.max(sys.bottom, ime.bottom);
            v.setPadding(paddingLeft, paddingTop, paddingRight, paddingBottom + bottom);
            return insets;
        });
    }

    public static void applyTopInset(View view) {
        if (view == null) return;
        final int paddingLeft = view.getPaddingLeft();
        final int paddingTop = view.getPaddingTop();
        final int paddingRight = view.getPaddingRight();
        final int paddingBottom = view.getPaddingBottom();
        ViewCompat.setOnApplyWindowInsetsListener(view, (v, insets) -> {
            Insets sys = insets.getInsets(WindowInsetsCompat.Type.systemBars());
            v.setPadding(paddingLeft, paddingTop + sys.top, paddingRight, paddingBottom);
            return insets;
        });
    }
}
