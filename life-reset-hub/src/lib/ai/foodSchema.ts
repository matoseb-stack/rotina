import * as z from "zod/v4";

/** Formato estruturado que o Claude devolve ao analisar a foto de uma refeição. */
export const FoodItemSchema = z.object({
  name: z.string().describe("Nome do alimento em português"),
  portion_description: z.string().describe("Porção estimada em linguagem natural, ex.: '1 prato raso', '2 colheres de sopa'"),
  estimated_grams: z.number().describe("Peso estimado da porção em gramas"),
  kcal: z.number(),
  protein_g: z.number(),
  carbs_g: z.number(),
  fat_g: z.number(),
  fiber_g: z.number(),
  confidence: z.enum(["baixa", "média", "alta"]),
  is_packaged: z.boolean().describe("true se for produto embalado/industrializado/de marca (barra de proteína, salgadinho, refrigerante…)"),
  brand: z.string().nullable().describe("Marca visível na embalagem, se houver"),
  product_query: z.string().nullable().describe("Termo de busca para bases nutricionais (marca + produto), para itens embalados"),
  barcode: z.string().nullable().describe("Código de barras legível na foto, se houver"),
});

export const FoodAnalysisSchema = z.object({
  is_food: z.boolean().describe("false se a imagem não mostra comida ou bebida"),
  meal_title: z.string().describe("Título curto para a refeição, ex.: 'Almoço: arroz, feijão e frango'"),
  items: z.array(FoodItemSchema),
  total_kcal: z.number(),
  total_protein_g: z.number(),
  total_carbs_g: z.number(),
  total_fat_g: z.number(),
  notes: z.array(z.string()).describe("Observações curtas: suposições feitas, molhos/óleos possivelmente ocultos, dicas"),
});

export type FoodItem = z.infer<typeof FoodItemSchema>;
export type FoodAnalysis = z.infer<typeof FoodAnalysisSchema>;

export const FOOD_SYSTEM_PROMPT = `Você é um nutricionista especializado em estimar a composição de refeições a partir de fotos.
Analise a imagem e identifique cada alimento ou bebida visível. Para cada item, estime a porção em gramas
usando referências visuais (tamanho do prato, talheres, mãos, embalagens) e calcule calorias e macronutrientes
com base em tabelas como TACO (Brasil) e USDA. Considere óleo de preparo, molhos e temperos quando forem prováveis
e mencione essas suposições em "notes".

Para produtos embalados ou de marca (barra de proteína, salgadinho, biscoito, iogurte, bebida etc.), marque
is_packaged=true, informe a marca e um product_query objetivo (marca + nome do produto + sabor) para que o app
consulte bases nutricionais externas; se o rótulo nutricional estiver legível, use os valores dele. Se houver
código de barras legível, transcreva-o.

Os totais devem ser a soma dos itens. Responda sempre em português do Brasil. Se a imagem não contiver comida,
retorne is_food=false, items vazio e totais zerados.`;
