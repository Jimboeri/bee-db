// Varroa treatment forms (treatmentAdd, treatMod): when the treatment type or
// insert date changes, show the type's description and instructions and fill
// in the removal date. forms.py wires it to the fields with onchange.

// ################################################################################
function pad(x)
{
    if (x < 10) return "0" + x;
    return x;
}

// ################################################################################
async function TreatRemoveDt(inDtID)
{
  
  // First get the value of the treatmentType from the form select
  var select = document.getElementById('id_treatmentType');
  const tTypeLines = document.getElementsByClassName("treatmentType");

  // Next construct the URL for our API call
 

  var url = new URL(window.location.protocol + "//" + window.location.host + "/beedb/api/treatmentType/viewByName/");
  url.searchParams.append("name", select.options[select.selectedIndex].text);

  // Make the API call
  const response = await fetch(url);
  const data = await response.json();

  if (data.length > 0)
  {
    //console.log(data[0]["name"])
    // ensure removal date is visible
    if (data[0]["requireRemoval"] == false) {
      document.getElementById("tRemoveDt").style.display = "none";
      if (document.getElementById("tCompleted") !== null){
        document.getElementById("tCompleted").style.display = "none";
      }
    } else {
      document.getElementById("tRemoveDt").style.display = "";
      if (document.getElementById("tCompleted") !== null){
        document.getElementById("tCompleted").style.display = "";
      }
    }

    //console.log("Show descr & instr")
    // make description & instruction visible and fill text
    document.getElementById("tDescr").style.display = "";
    document.getElementById("tInstr").style.display = "";
    document.getElementById("tDescrTxt").innerHTML = data[0]["description"]
    document.getElementById("tInstrTxt").innerHTML = data[0]["instructions"]

    // convert days in hive to milliseconds
    addMs = data[0]["daysInHive"] * 24 * 60 * 60 * 1000;

    // Get the insert date from the form
    const insDtTxt = document.getElementById(inDtID).value;
    const insDt = new Date(insDtTxt);
    //console.log(insDt);

    // The date box is empty, or not a whole date yet, while someone types
    // (card 941): leave the removal date alone until it is.
    if (!insDtTxt || isNaN(insDt.getTime())) {
      return;
    }

    // newT is new date in ms
    newT = insDt.getTime() + addMs;
    // newDt is today plus days in hive
    nextDt = new Date(newT)
    // create date in the date box's format, YYYY-MM-DD
    formDt = nextDt.getFullYear() + "-" + pad(nextDt.getMonth()+1) + "-" + pad(nextDt.getDate())
    // update form field
    document.getElementById("id_removeDt").value = formDt;
  } else {
    console.log("No API response")
    for (let i = 0; i < tTypeLines.length; i++) {
      tTypeLines[i].style.display = "none";
    }
    document.getElementById("tDescrTxt").innerHTML = "";
    document.getElementById("tInstrTxt").innerHTML = "";
  }
}
