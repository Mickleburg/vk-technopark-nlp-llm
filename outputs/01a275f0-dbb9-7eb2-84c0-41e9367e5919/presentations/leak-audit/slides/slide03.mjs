import {sheet,teal,muted} from './base.mjs';
export async function slide03(p,c){
 const {s,t,footer}=sheet(p,c,3,'Готовые инструменты','Как проверить подозрительный столбец',false,'Документация\nhttps://docs.aws.amazon.com/sagemaker/latest/dg/data-wrangler-analyses.html\nhttps://docs.deepchecks.com/stable/tabular/auto_checks/train_test_validation/index.html\nhttps://scikit-learn.org/stable/modules/cross_validation.html');
 const rows=[
 ['SageMaker Data Wrangler','Показывает, какие признаки теснее всего связаны с целевой переменной.'],
 ['Deepchecks','Ищет пересечения между обучающей и тестовой выборками.'],
 ['scikit-learn','Помогает разбить данные по группам или по времени.']
 ];
 rows.forEach(([tool,what],i)=>{
 const y=188+110*i;
 t('tool '+i,tool,64,y,426,85,27,{bold:true});
 t('role '+i,what,515,y,697,85,25,{color:muted});
 });
 t('novelty','Мы добавили повторное обучение. Так можно измерить, насколько изменится ROC-AUC конкретной модели без каждого из признаков.',64,520,1150,102,28,{bold:true,color:teal});
 footer('Возможности инструментов взяты из документации AWS, Deepchecks и scikit-learn. Ссылки есть в заметках.');
 return s;
}
