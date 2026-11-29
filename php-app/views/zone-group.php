<?php declare(strict_types=1); namespace Annam; $title=$id?'Edit delivery pincode':'New delivery pincode'; if(!$areas)$areas=[['active'=>true]];?>
<link rel="stylesheet" href="<?= e(asset_url('zone-areas.css')) ?>">
<a class="o-crumb" href="/manage/zones/">← Delivery areas</a>
<form method="post" class="o-form o-card" data-zone-editor><?= csrf() ?>
<p class="zone-intro">Enter the pincode once. Add each area below with its own delivery charge. Customers select their area at checkout.</p>
<?php if($form_error):?><p class="o-flash o-flash-error" role="alert"><?= e($form_error) ?></p><?php endif;?>
<label class="o-field zone-pincode"><span>Pincode *</span><input name="pincode" value="<?= e($record['pincode']??'') ?>" inputmode="numeric" pattern="[1-9][0-9]{5}" maxlength="6" required></label>
<div class="zone-rows" data-zone-rows><?php foreach($areas as $index=>$area)require __DIR__.'/zone-area.php';?></div>
<button type="button" class="o-btn" data-zone-add>+ Add area</button>
<p>To stop delivery to a saved area, turn off Delivering in that row.</p>
<template><?php $index='__prefix__';$area=['active'=>true];require __DIR__.'/zone-area.php';?></template>
<div class="o-form-bar"><a class="o-btn" href="/manage/zones/">Cancel</a><?php if(!$id):?><button class="o-btn" type="submit" name="save_add">Save and add another pincode</button><?php endif;?><button type="submit" class="o-btn o-btn-primary">Save pincode &amp; areas</button></div>
</form><script src="<?= e(asset_url('zone-areas.js')) ?>" defer></script>
