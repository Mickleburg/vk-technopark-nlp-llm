import {sheet,mint} from './base.mjs';
export async function slide01(p,c){
 const {s,t,footer}=sheet(p,c,1,'МГТУ-NLP/LLM-11','',true);
 t('project','LeakCheck',59,140,1100,144,106,{bold:true});
 t('subtitle','Поиск утечек данных при обучении\nмоделей классификации',64,294,1140,145,48);
 t('first author','Шалимов Даниил',65,505,1148,53,29,{color:mint});
 t('second author','Голубчиков Степан',65,561,1148,53,29,{color:mint});
 footer('Итоговый проект по NLP и LLM, 29 декабря');
 return s;
}
