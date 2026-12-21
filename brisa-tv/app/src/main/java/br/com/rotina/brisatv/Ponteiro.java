package br.com.rotina.brisatv;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.os.SystemClock;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;

/** Ponteiro de mouse controlado pelas setas; nas bordas, rola a página. */
final class Ponteiro extends View {
    private static final long SOME_EM = 4_000;
    private final View alvo;
    private final Paint tinta = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path seta = new Path();
    private final Runnable sumir = () -> setVisibility(INVISIBLE);
    float x = -1, y;
    private long inicioDoToque;

    Ponteiro(Context c, View alvo) {
        super(c);
        this.alvo = alvo;
        float d = c.getResources().getDisplayMetrics().density;
        seta.lineTo(0, 22 * d);
        seta.lineTo(6 * d, 17 * d);
        seta.lineTo(16 * d, 16 * d);
        seta.close();
        tinta.setStrokeWidth(2 * d);
        tinta.setStrokeJoin(Paint.Join.ROUND);
    }

    @Override
    protected void onSizeChanged(int w, int h, int ow, int oh) {
        if (x < 0) {
            x = w / 2f;
            y = h / 2f;
        }
        x = Math.min(x, w - 1);
        y = Math.min(y, h - 1);
    }

    @Override
    protected void onDraw(Canvas c) {
        c.translate(x, y);
        tinta.setStyle(Paint.Style.FILL);
        tinta.setColor(Ui.FOCO);
        c.drawPath(seta, tinta);
        tinta.setStyle(Paint.Style.STROKE);
        tinta.setColor(0xFF071519);
        c.drawPath(seta, tinta);
    }

    /** Devolve true se a tecla é do ponteiro. */
    boolean tecla(KeyEvent e) {
        int k = e.getKeyCode();
        boolean ok = k == KeyEvent.KEYCODE_DPAD_CENTER || k == KeyEvent.KEYCODE_ENTER
                || k == KeyEvent.KEYCODE_NUMPAD_ENTER;
        int dx = k == KeyEvent.KEYCODE_DPAD_RIGHT ? 1 : k == KeyEvent.KEYCODE_DPAD_LEFT ? -1 : 0;
        int dy = k == KeyEvent.KEYCODE_DPAD_DOWN ? 1 : k == KeyEvent.KEYCODE_DPAD_UP ? -1 : 0;
        if (!ok && dx == 0 && dy == 0) return false;
        setVisibility(VISIBLE);
        removeCallbacks(sumir);
        postDelayed(sumir, SOME_EM);
        if (ok) {
            if (e.getRepeatCount() == 0) tocar(e.getAction() == KeyEvent.ACTION_DOWN);
        } else if (e.getAction() == KeyEvent.ACTION_DOWN) {
            mover(dx, dy, e.getRepeatCount());
        }
        return true;
    }

    private void mover(int dx, int dy, int repeticoes) {
        // Um toque anda pouco, para acertar; segurando, acelera.
        int passo = Ui.dp(getContext(), Math.min(8 + repeticoes * 3, 36));
        float nx = x + dx * passo, ny = y + dy * passo;
        x = Math.max(0, Math.min(nx, getWidth() - 1));
        y = Math.max(0, Math.min(ny, getHeight() - 1));
        if (nx != x || ny != y) rolar(nx == x ? 0 : dx, ny == y ? 0 : -dy);
        invalidate();
    }

    private void tocar(boolean desce) {
        long agora = SystemClock.uptimeMillis();
        if (desce) inicioDoToque = agora;
        MotionEvent m = MotionEvent.obtain(inicioDoToque, agora,
                desce ? MotionEvent.ACTION_DOWN : MotionEvent.ACTION_UP, x, y, 0);
        m.setSource(InputDevice.SOURCE_TOUCHSCREEN);
        alvo.dispatchTouchEvent(m);
        m.recycle();
    }

    private void rolar(float h, float v) {
        MotionEvent.PointerProperties p = new MotionEvent.PointerProperties();
        p.toolType = MotionEvent.TOOL_TYPE_MOUSE;
        MotionEvent.PointerCoords c = new MotionEvent.PointerCoords();
        c.x = x;
        c.y = y;
        c.setAxisValue(MotionEvent.AXIS_HSCROLL, h);
        c.setAxisValue(MotionEvent.AXIS_VSCROLL, v);
        long agora = SystemClock.uptimeMillis();
        MotionEvent m = MotionEvent.obtain(agora, agora, MotionEvent.ACTION_SCROLL, 1,
                new MotionEvent.PointerProperties[]{p}, new MotionEvent.PointerCoords[]{c},
                0, 0, 1, 1, 0, 0, InputDevice.SOURCE_MOUSE, 0);
        alvo.dispatchGenericMotionEvent(m);
        m.recycle();
    }

    @Override
    protected void onDetachedFromWindow() {
        removeCallbacks(sumir);
        super.onDetachedFromWindow();
    }
}
