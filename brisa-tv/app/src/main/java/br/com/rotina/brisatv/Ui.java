package br.com.rotina.brisatv;

import android.app.Activity;
import android.content.Context;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.LayerDrawable;
import android.graphics.drawable.StateListDrawable;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

/** Peças visuais comuns a todas as telas. */
final class Ui {
    static final int CLARO = 0xFFEAF4F2;
    static final int SUAVE = 0xFFA3BDBC;
    static final int FOCO = 0xFFF2B66D;
    static final int CARTAO = 0xFF17363F;

    static int dp(Context c, float v) {
        return Math.round(v * c.getResources().getDisplayMetrics().density);
    }

    static TextView texto(Context c, CharSequence s, float sp, int cor) {
        TextView t = new TextView(c);
        t.setText(s);
        t.setTextSize(sp);
        t.setTextColor(cor);
        return t;
    }

    static Typeface medio() {
        return Typeface.create("sans-serif-medium", Typeface.NORMAL);
    }

    /** Coluna com a margem segura de TV: telas antigas cortam as bordas da imagem. */
    static LinearLayout coluna(Context c) {
        LinearLayout l = new LinearLayout(c);
        l.setOrientation(LinearLayout.VERTICAL);
        l.setPadding(dp(c, 48), dp(c, 28), dp(c, 48), dp(c, 28));
        l.setClipChildren(false);
        l.setClipToPadding(false);
        return l;
    }

    /** Tela secundária: título e conteúdo que rola. Devolve a coluna do conteúdo. */
    static LinearLayout pagina(Activity a, String titulo) {
        LinearLayout col = coluna(a);
        TextView t = texto(a, titulo, 28, CLARO);
        t.setPadding(0, 0, 0, dp(a, 16));
        col.addView(t);
        ScrollView rolagem = new ScrollView(a);
        rolagem.setClipChildren(false);
        rolagem.setClipToPadding(false);
        rolagem.setFocusable(false);
        rolagem.addView(col);
        a.setContentView(rolagem);
        return col;
    }

    private static Drawable caixa(Context c, int cor, boolean foco) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(cor);
        g.setCornerRadius(dp(c, 8));
        if (!foco) return g;
        GradientDrawable borda = new GradientDrawable();
        borda.setColor(FOCO);
        borda.setCornerRadius(dp(c, 11));
        LayerDrawable l = new LayerDrawable(new Drawable[]{borda, g});
        int e = dp(c, 3);
        l.setLayerInset(1, e, e, e, e);
        return l;
    }

    /** Deixa a view navegável pelo controle, com moldura e leve aumento no foco. */
    static void focavel(View v, int cor, Runnable aoClicar) {
        Context c = v.getContext();
        StateListDrawable s = new StateListDrawable();
        s.addState(new int[]{android.R.attr.state_focused}, caixa(c, cor, true));
        s.addState(new int[]{android.R.attr.state_pressed}, caixa(c, cor, true));
        s.addState(new int[]{}, caixa(c, cor, false));
        v.setBackground(s);
        v.setFocusable(true);
        v.setClickable(true);
        v.setOnClickListener(x -> aoClicar.run());
        v.setOnFocusChangeListener((x, f) -> {
            float e = f ? 1.05f : 1f;
            x.animate().scaleX(e).scaleY(e).setDuration(120).start();
            x.setTranslationZ(f ? dp(c, 6) : 0);
        });
    }

    /**
     * Pede o foco só depois que a janela existe. Antes disso, aparelhos que se
     * declaram "de toque" (TV Box genérica) ignoram o pedido.
     */
    static void focar(View v) {
        v.post(v::requestFocus);
    }

    /** Cartão só com o logotipo. A setinha no canto indica que o app não está instalado. */
    static FrameLayout logotipo(Context c, Servicos.Servico s, boolean instalado, boolean preencher,
                                Runnable aoClicar) {
        FrameLayout f = new FrameLayout(c);
        focavel(f, s.cor, aoClicar);
        // O nome não aparece, mas o leitor de tela precisa dele.
        f.setContentDescription(instalado ? s.nome : s.nome + ", não instalado");
        int m = dp(c, 3);
        f.setPadding(m, m, m, m);
        ImageView i = new ImageView(c);
        i.setImageResource(s.logo);
        i.setScaleType(preencher ? ImageView.ScaleType.CENTER_CROP : ImageView.ScaleType.FIT_CENTER);
        GradientDrawable recorte = new GradientDrawable();
        recorte.setCornerRadius(dp(c, 8));
        i.setBackground(recorte);
        i.setClipToOutline(true);
        FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(-1, -1);
        if (!preencher) lp.setMargins(dp(c, 36), dp(c, 36), dp(c, 36), dp(c, 36));
        f.addView(i, lp);
        if (!instalado) {
            TextView t = texto(c, "↓", 13, CLARO);
            t.setGravity(Gravity.CENTER);
            GradientDrawable g = new GradientDrawable();
            g.setShape(GradientDrawable.OVAL);
            g.setColor(0xCC071519);
            t.setBackground(g);
            FrameLayout.LayoutParams canto = new FrameLayout.LayoutParams(dp(c, 22), dp(c, 22),
                    Gravity.END | Gravity.BOTTOM);
            canto.setMargins(0, 0, dp(c, 6), dp(c, 6));
            f.addView(t, canto);
        }
        return f;
    }

    /** Cartão de app comum: ícone e nome. */
    static LinearLayout app(Context c, CharSequence nome, Drawable icone, Runnable aoClicar) {
        LinearLayout col = new LinearLayout(c);
        col.setOrientation(LinearLayout.VERTICAL);
        col.setGravity(Gravity.CENTER);
        focavel(col, CARTAO, aoClicar);
        ImageView i = new ImageView(c);
        i.setImageDrawable(icone);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(dp(c, 36), dp(c, 36));
        lp.bottomMargin = dp(c, 6);
        col.addView(i, lp);
        TextView t = texto(c, nome, 14, CLARO);
        t.setGravity(Gravity.CENTER);
        t.setSingleLine(true);
        t.setEllipsize(TextUtils.TruncateAt.END);
        t.setPadding(dp(c, 6), 0, dp(c, 6), 0);
        col.addView(t);
        return col;
    }

    /** Linha larga com título e explicação, usada em Ajustes. */
    static LinearLayout opcao(Context c, String titulo, String detalhe, Runnable aoClicar) {
        LinearLayout l = new LinearLayout(c);
        l.setOrientation(LinearLayout.VERTICAL);
        l.setPadding(dp(c, 20), dp(c, 12), dp(c, 20), dp(c, 12));
        focavel(l, CARTAO, aoClicar);
        // Linha larga não aumenta no foco, para não encostar nas bordas da TV.
        l.setOnFocusChangeListener(null);
        TextView t = texto(c, titulo, 18, CLARO);
        t.setTypeface(medio());
        l.addView(t);
        l.addView(texto(c, detalhe, 14, SUAVE));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.bottomMargin = dp(c, 10);
        l.setLayoutParams(lp);
        return l;
    }

    /** Grade com colunas de largura igual. */
    static void grade(LinearLayout pai, java.util.List<? extends View> itens, int colunas, int alturaDp) {
        Context c = pai.getContext();
        LinearLayout linha = null;
        for (int n = 0; n < itens.size(); n++) {
            if (n % colunas == 0) {
                linha = new LinearLayout(c);
                linha.setClipChildren(false);
                LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, dp(c, alturaDp));
                lp.bottomMargin = dp(c, 12);
                pai.addView(linha, lp);
            }
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, -1, 1);
            if (n % colunas > 0) lp.leftMargin = dp(c, 12);
            linha.addView(itens.get(n), lp);
        }
        // Completa a última linha para os cartões não esticarem.
        for (int n = itens.size(); n % colunas != 0; n++) {
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, -1, 1);
            lp.leftMargin = dp(c, 12);
            linha.addView(new View(c), lp);
        }
    }

    private Ui() {}
}
